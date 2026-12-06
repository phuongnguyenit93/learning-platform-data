# Managing Backstage Versions with a Compatible Package Set

**Chapter: Upgrades**

Backstage is an extensible platform composed of many packages: core, frontend, backend, official plugins, and internal plugins. A portal can run reliably for a long time, yet gradually accumulate risk as package versions drift, plugins lose compatibility, the Node.js runtime changes, or an upgrade introduces migrations and configuration changes.

Managing Backstage versions is therefore not as simple as changing a version number in a `package.json`. The platform team must manage **a compatible package set**, along with the toolchain, plugins, configuration, database, and deployment process. A release train may contain multiple packages with their own individual version numbers; you should not force all `@backstage/*` packages to have the exact same version number. Use Backstage's versioning mechanism to select compatible packages, then verify them via the lockfile, build, and portal tests.

This lesson belongs to the `DEVOPS_BACKSTAGE` service. The objective is to establish a workflow for inventorying, selecting versions, performing controlled upgrades, testing plugins and migrations, deploying across environments, observing post-upgrade behavior, and recovering when errors occur.

## 1. Why Must You Manage a Compatible Package Set?

A Backstage application typically consists of several package groups:

| Group | Examples | Role |
|---|---|---|
| CLI and tooling | `@backstage/cli` | Build, test, package, version management |
| Core frontend | `@backstage/core-app-api`, `@backstage/core-components` | Shared runtime and components |
| Core backend | `@backstage/backend-app-api`, `@backstage/backend-plugin-api` | Backend runtime and extension points |
| Plugins | Catalog, Scaffolder, TechDocs, Kubernetes | Portal capabilities |
| Plugin frontend | Plugin UI and API client | Rendering and calling backend APIs |
| Plugin backend | Router, processor, scheduler, integration | Server-side processing |
| Internal packages | Shared UI, policy, custom plugins | Organization-specific rules |
| Toolchain | Node.js, Yarn, TypeScript | Build and runtime |

A plugin may depend on APIs from core packages, another plugin, or external libraries. Upgrading one package can change peer dependencies or interfaces that another package relies on.

For example, upgrading the Catalog backend while keeping an internal plugin on an older API can cause TypeScript compilation failures or plugin startup errors. Conversely, successfully installing dependencies does not prove that the combination is compatible at runtime.

## 2. Understanding Release Lines and Version Compatibility Principles

Backstage releases many packages on a coordinated release cadence, yet each package retains its own version number. A compatible package set can consist of different version numbers. During an upgrade, the CLI bumps `@backstage/*` packages together to preserve dependency relationships between them; this does not mean every package must carry the same version number.

Rules:

- Do not arbitrarily set all `@backstage/*` packages to the same version number.
- Use the Backstage CLI/versioning workflow to update packages belonging to a compatible release line.
- Keep internal packages compatible with the APIs and peer dependencies they declare.
- Do not mix packages from the `stable` release line with `next`, `alpha`, or prerelease packages without an experimental plan.
- Read the changelog and breaking changes for packages that have changed.
- Commit both package manifests and the lockfile in the same pull request.

Version compatibility is not just about semver ranges. You must verify peer dependencies, backend APIs, frontend APIs, Node.js, package manager, database migrations, and configuration.

## 3. Distinguishing Declared, Resolved, and Runtime Versions

There are three version layers to control:

1. **Declared version:** the range written in `package.json`, such as an exact version or a semver range.
2. **Resolved version:** the actual version locked in `yarn.lock` or the corresponding lockfile.
3. **Runtime artifact:** the dependencies actually packaged in the running image/build.

If `package.json` specifies a broad range, two dependency installs can resolve differently if the lockfile is not preserved or if the pipeline does not install from the lockfile. If the lockfile has changed while the production image remains an older artifact, the runtime does not yet reflect the change.

Each release should record:

- Git commit SHA.
- `package.json` and lockfile revision.
- Node.js and package manager version.
- Backstage CLI version.
- Container image digest.
- Build ID and environment.
- Migration/config revision.

When an incident occurs, this information helps pinpoint the exact artifact currently running.

## 4. Inventorying Packages Before Upgrading

Before bumping versions, compile an inventory:

| Item | What to Record |
|---|---|
| Backstage app | Repository, app version/release line, commit |
| CLI | `@backstage/cli` version |
| Core packages | Names and resolved versions |
| Official plugins | Plugin, frontend/backend, version |
| Internal plugins | Owner, APIs, peer dependencies, tests |
| Third-party dependencies | Version, advisories, compatibility |
| Runtime | Node.js version and base image |
| Package manager | Yarn/npm/pnpm version and lockfile |
| Database | Engine, schema, migration state |
| Config | `app-config` files, secret references, schema |
| Deployment | Helm/Kubernetes manifests, replicas, rollback target |

You can use the package manager to inspect the dependency tree and package versions. For example, with Yarn:

~~~bash
yarn list --pattern '@backstage/'
yarn backstage-cli --help
~~~

Commands and output may vary depending on your Yarn and Backstage CLI versions. If a command does not exist in the currently installed CLI, check the help output for that exact version rather than installing a newer CLI solely to run an inventory.

## 5. Checking the Toolchain Before Changing Packages

Backstage builds and runtimes depend on Node.js, the package manager, and native dependencies. A package upgrade may require a newer runtime.

Verify:

- The Node.js version supported by the project and packages.
- The Yarn major/minor version used by the repository.
- The TypeScript version and compiler options.
- Python/Docker if required by the TechDocs builder or other tools.
- The OS/base image and native libraries.
- The CI runner image.
- Whether the local development image and production image are consistent.

Example of recording toolchain versions:

~~~bash
node --version
yarn --version
yarn backstage-cli --version
~~~

Do not upgrade Node.js or Yarn simultaneously with a major package upgrade unless necessary. Separating runtime changes from Backstage changes makes root-cause isolation much easier.

## 6. Reading `package.json` and the Lockfile Properly

A Backstage app typically has a root `package.json` and individual `package.json` files inside workspace packages. Identify the package manager and workspace configuration before making edits.

Example simplified structure:

~~~text
backstage-portal/
├── package.json
├── yarn.lock
├── app-config.yaml
├── packages/
│   ├── app/
│   │   └── package.json
│   └── backend/
│       └── package.json
└── plugins/
    └── catalog-policy/
        └── package.json
~~~

Actual repository structures may differ. Do not assume every repository uses this exact layout.

Check:

- Whether dependencies are declared at the root or in workspace packages.
- Whether there are duplicate dependencies.
- Which packages are direct dependencies and which are transitive.
- Which peer dependency warnings currently exist.
- Whether there are overrides/resolutions forcing specific versions.
- Whether the lockfile is committed and CI uses frozen/immutable installs.
- Whether build/test scripts invoke the correct workspace CLI.

Never delete the lockfile blindly to "solve" dependency errors. Doing so can update hundreds of packages outside the intended scope.

## 7. Using the Backstage CLI to Bump Versions

The Backstage CLI provides a version management workflow for Backstage packages. In repositories using Yarn, the typical command is:

~~~bash
yarn backstage-cli versions:bump
~~~

By default, the command updates `@backstage/*` packages according to the `main` release line. You can select `next` to test an earlier release line or specify a specific approved version. For example:

~~~bash
yarn backstage-cli versions:bump --release next
yarn backstage-cli versions:bump --pattern '@{backstage,roadiehq}/*'
~~~

Run only the single option appropriate for the branch's goal; the lines above illustrate different options, not commands to be run sequentially. You can use `--release <version>` to select a specific approved release. Per current Backstage guidance, `main` is the primary release line updated on a monthly cadence, while `next` is an earlier release line on a weekly cadence. Re-verify the schedule and policy in the release documentation before each upgrade, as processes may change. Downgrading across multiple releases can cause package mismatches, so do not treat `versions:bump --release` as a general-purpose rollback mechanism.

If the repository uses the Backstage Yarn plugin, you can install it following the official guide:

~~~bash
yarn plugin import https://versions.backstage.io/v1/tags/main/yarn-plugin
~~~

This plugin enables using the `backstage:^` descriptor in `package.json` and resolves the overall release version from `backstage.json`. When adopting it, commit both the plugin configuration and `backstage.json`; ensure this file is included in CI and container builds. Verify compatibility between your Yarn version and the plugin before converting an existing monorepo.

After bumping:

1. Review the `package.json` diffs at the root and across workspaces.
2. Check which packages were added, removed, or changed in version.
3. Inspect peer dependencies and dependency conflicts.
4. Install dependencies according to the lockfile/workspace.
5. Review the `yarn.lock` diff.
6. Confirm there are no unexpected prerelease packages.
7. Check dependency deduplication using the appropriate command for your Yarn version; newer CLIs no longer provide `versions:check`.

Do not treat the bump command as an automated operation requiring no review. The CLI helps select a version set; the platform team must still verify compatibility for internal plugins and runtime environments.

## 8. Choosing an Upgrade Strategy: Patch, Minor, or Major

| Change Type | Characteristics | Approach |
|---|---|---|
| Patch | Bug/vulnerability fixes, usually minimal API changes | Group into small batches, run regression tests |
| Minor | May add capabilities or semver-compatible changes | Read changelog, verify peer deps and config |
| Major | Likely breaking APIs or large migrations | Create a dedicated migration plan, break into phases |
| Prerelease | APIs or behavior may still change | Test only in a sandbox or separate branch |
| Runtime upgrade | Node.js/package manager/base image changes | Separate or coordinate via a compatibility matrix |

Do not assess risk solely by the words patch, minor, or major. An internal plugin can undergo significant behavior changes in a minor release; a patch in a critical dependency might require building a new image and an emergency rollout.

Prioritize security advisories and supported runtimes, but ensure corresponding tests and recovery paths are in place.

## 9. Managing Official and Internal Plugins

For each plugin, verify:

- Whether frontend and backend plugins belong to the same compatible release line.
- Peer dependencies with core packages.
- Deprecated or removed APIs.
- Backend extension points and service dependencies.
- New config schemas.
- Permission requirements.
- External provider SDK versions.
- Changes to database migrations or background tasks.
- Test coverage and ownership.

Internal plugins should declare peer dependencies explicitly rather than relying on incidental root dependencies. If a plugin uses unsupported internal APIs, upgrading Backstage can break the plugin even if the TypeScript build does not catch all runtime behavior changes.

A plugin with no active maintainer or no tests should be flagged as an upgrade risk and addressed before upgrading core packages.

## 10. Handling Peer Dependencies and Dependency Conflicts

Peer dependencies describe the packages a plugin expects the host application to provide. When a version falls outside the supported range, the package manager may warn or fail installation depending on its configuration.

Process:

1. Read the full conflict message.
2. Identify the package declaring the peer dependency.
3. Check the resolved version of the host package.
4. Check which plugin release supports the host version.
5. Upgrade the plugin or adjust the host package to a compatible release set.
6. Use overrides/resolutions only when backed by technical justification, tests, and an owner.
7. Document an expiration timeline to remove any override if it is a temporary workaround.

Do not use `--force` or `--legacy-peer-deps` to mask conflicts in production pipelines. A successful install achieved by ignoring peer dependencies does not prove runtime safety.

## 11. Upgrading the Backend System and Migrating Plugins

Backstage may use the legacy backend system or the new backend system depending on the application's history. Avoid bundling a major architectural migration into a routine package bump without a dedicated plan.

When migrating a plugin to the new backend system, check:

- How plugins and extensions are registered.
- Injected backend services.
- Routers and HTTP authentication.
- Database services and migrations.
- Scheduler, lifecycle, and shutdown behavior.
- Permission integration.
- Plugin-to-plugin service credentials.
- Test harnesses and startup wiring.

Some plugins include database migrations or schema changes. Determine whether migrations run automatically at startup or require a separate operational step per the plugin/version documentation. Do not assume every migration can be rolled back simply by downgrading package versions.

Split the work into waves: upgrade compatible packages first and migrate the backend system afterward, or vice versa, based on verified dependencies. Each wave must have its own tests and rollback/roll-forward plan.

## 12. Configuration and `app-config` Compatibility

Package upgrades can add, rename, or remove config keys. Backstage plugins typically provide config schemas; use schema validation during build/startup to detect invalid or missing keys.

Check:

- `app-config.yaml` and environment-specific files.
- Config schemas of new plugin versions.
- Environment variable substitutions.
- Secret references and secret managers.
- URLs, base paths, ingress, and proxies.
- Auth providers and sign-in resolvers.
- TechDocs builder/publisher settings.
- Catalog locations and processors.
- Scaffolder actions.
- Kubernetes/cloud integrations.

Do not commit real secrets into `app-config`. If a config key changes, phase in backward-compatible configuration as needed so some replicas do not run with old config while others run with new config.

## 13. Databases and Data Migrations

Database migrations are the part most likely to make an application rollback unsafe.

Before upgrading:

- Identify which plugins have migrations.
- Review migration ordering and backup requirements.
- Verify supported database engines/versions.
- Evaluate locks, table rewrites, index builds, and execution duration.
- Estimate storage and connection impact.
- Check whether migrations are idempotent.
- Determine backward compatibility between old code and the new schema.
- Perform a restore test in a staging environment.

If a migration uses expand-contract, the sequence may look like:

1. Expand the schema so both old and new code can operate.
2. Deploy code capable of reading/writing the compatible schema.
3. Backfill and validate data.
4. Switch logic to the new structure.
5. Wait until the rollback window closes.
6. Contract the schema in a separate change.

Do not execute destructive migrations at the same time as cutover if you still require the ability to roll back to old code. Once a schema has changed incompatibly, choose roll-forward or restore/compensation according to your data recovery plan.

## 14. Building a Compatibility Matrix

Before merging, explicitly document the verified combination.

| Component | Current | Candidate | Verification |
|---|---|---|---|
| Backstage CLI | Running version | Target version | Build/version commands |
| Core frontend/backend | Current resolved set | New release set | Compile, startup, API contracts |
| Official plugins | Current versions | Compatible versions | Peer deps and plugin tests |
| Internal plugins | Current APIs | Compatible APIs | Unit/integration tests |
| Node.js | Current runtime | Supported runtime | CI and container smoke tests |
| Yarn | Current package manager | Target version | Immutable install |
| Database | Current schema | Post-migration schema | Migration/restore/compatibility |
| Config | Current keys | Post-upgrade keys | Config schema validation |

Mark each row `PASS`/`FAIL`/`UNKNOWN`. Do not release if a required dependency is `UNKNOWN` without an explicit risk-acceptance decision.

This matrix should be stored alongside the pull request or release record so future upgrades can reuse it.

## 15. Performing the Upgrade on a Separate Branch

Example Git workflow:

~~~bash
git checkout -b chore/backstage-upgrade
yarn backstage-cli versions:bump
yarn install
yarn dedupe
git diff -- package.json yarn.lock
~~~

Command names and install steps depend on your CLI and package manager. `versions:check` was removed from the Backstage CLI in newer releases; use `yarn dedupe` on Yarn versions that support it, or `yarn-deduplicate` for Yarn Classic. Verify the options for your current package manager before adding deduplication to CI.

After updating dependencies:

- Review every modified `package.json`.
- Review the lockfile diff.
- Do not ignore peer dependency warnings.
- Run formatters/linters and typechecking.
- Run unit and integration tests.
- Build both frontend and backend.
- Boot the backend with staging configuration.
- Verify plugin routes and catalog ingestion.
- Test critical user journeys.

Do not manually edit the lockfile to force dependency resolution. Fix the manifest/constraints at the source and let the package manager regenerate the lockfile.

When comparing changes between two releases, use the Backstage Upgrade Helper and read the changelog of `@backstage/create-app`. The `create-app` template does not automatically update previously scaffolded repositories; scaffolding changes and migrations may need to be applied deliberately. For releases with official codemods, run the version-appropriate recipe on a dedicated branch, review the diff, and re-test rather than applying bulk changes blindly.

## 16. CI Quality Gates for Upgrade Pull Requests

An upgrade pipeline should include the following gates:

| Gate | Purpose | Pass Criteria |
|---|---|---|
| Dependency install | Verify reproducible lockfile | Frozen/immutable install succeeds |
| Version policy | Validate release set | No unapproved prereleases or overrides |
| Peer dependencies | Detect host/plugin mismatches | No unresolved conflicts |
| Typecheck | Catch API breaks | TypeScript compilation succeeds |
| Lint/format | Maintain code standards | Zero errors |
| Unit tests | Verify behavior | Tests pass |
| Integration tests | Verify plugin interactions | Contracts and auth flows pass |
| Build | Verify bundle/image | Artifact builds succeed |
| Config validation | Verify `app-config` | Schema validation passes |
| Migration test | Verify database changes | Staging migration/restore test passes |
| Security scan | Check dependency advisories | Findings handled per policy |

A green CI pipeline does not replace a staging smoke test. Issues such as provider permissions, database migration locks, or plugin startup ordering may only surface when the application actually runs.

## 17. Deploying Upgrades Across Environments

Do not upgrade all production portal replicas simultaneously before verifying the artifact.

A suggested sequence:

1. Local/CI: install, typecheck, test, and build.
2. Development: verify plugins and integration configuration.
3. Staging: test migrations, auth, Catalog, TechDocs, Scaffolder, and external providers.
4. Pilot/internal users: observe real user journeys.
5. Production: roll out using an appropriate strategy with a rollback reserve.

With Kubernetes, you can use Rolling Update or Blue-Green for the Backstage application. However, evaluate database migrations and plugin compatibility before running multiple backend versions concurrently.

If old and new backends access the database simultaneously, verify that both are schema-compatible. Otherwise, use a maintenance window or a multi-step migration strategy.

## 18. Post-Upgrade Verification

After deploying the Candidate, verify by user journey:

- Users can sign in and identity mapping is accurate.
- Catalog entities load, refresh, and are searchable.
- Ownership and relations are intact.
- Software Templates create tasks and repositories successfully.
- Scaffolder actions call providers with the right permissions.
- TechDocs build/read/publisher flows work.
- The Kubernetes plugin queries the expected clusters and namespaces.
- Permission policies return the expected decisions.
- Backend schedulers and background tasks are running.
- Logs, traces, metrics, and alerts are receiving data.
- Database migrations and plugin startup are error-free.

Do not check only whether the home page loads. The portal may serve the frontend while critical backend plugins have failed or new tasks are not executing.

## 19. Rollback and Roll-Forward

Rollback should be segmented by layer:

| Layer | Recovery Method | Questions to Verify |
|---|---|---|
| Application image | Redeploy previous image digest | Does the old artifact still exist and match the runtime? |
| Package set | Rebuild from known-good commit/lockfile | Are the old lockfile and toolchain reproducible? |
| Config | Restore config revision | Are secret references and schemas compatible? |
| Database | Restore or migration recovery | Was the migration destructive? Is backup/PITR available? |
| Plugin integration | Disable/degrade or restore credentials/config | Does it affect other Catalog/TechDocs/Scaffolder flows? |
| Frontend assets | Redeploy backend-compatible bundle | Do frontend and backend APIs match? |

Do not simply revert an image tag and declare rollback complete. If a migration altered the schema, old code may fail to run. If a new frontend calls APIs unsupported by an old backend, coordinate synchronized deployment or maintain a compatibility layer.

When rollback is unsafe, choose a roll-forward fix, disable the failing plugin, apply compensation, or restore according to a tested runbook.

## 20. Managing Security Advisories and Dependency Drift

Do not wait for a major upgrade cycle to remediate vulnerabilities. Maintain an inventory and monitor advisories periodically.

Process:

- Scan direct and transitive dependencies.
- Triage by severity, exploitability, and exposure.
- Identify affected packages and dependency paths.
- Select a fixed version within the compatibility set.
- Run focused tests on the modified packages.
- Record an exception with an owner and expiry if upgrading is blocked.
- Check base images and runtime dependencies.
- Re-scan after building to confirm the artifact is updated.

Dependency drift occurs when local, CI, and production environments use different packages or runtimes. Use lockfiles, immutable installs, pinned toolchains, and image digests to minimize drift.

## 21. Backstage Upgrade Runbook

**Step 1 – Preparation**

- Assign an upgrade owner and change window.
- Record the current release, package set, runtime, and image digest.
- Inventory official/internal plugins and database migrations.
- Define SLOs, rollback targets, and a communication plan.

**Step 2 – Selecting a compatible set**

- Read release notes and changelogs.
- Run the Backstage CLI version workflow.
- Review `package.json` and the lockfile.
- Check peer dependencies and prereleases.
- Verify Node.js/Yarn compatibility.

**Step 3 – Upgrading on a branch**

- Bump package versions.
- Install dependencies from the lockfile.
- Address API/config migrations.
- Run typecheck, lint, and unit/integration tests.
- Build frontend and backend.

**Step 4 – Staging verification**

- Back up and test database migrations.
- Deploy the Candidate.
- Verify auth, Catalog, TechDocs, Scaffolder, and integrations.
- Inspect logs, metrics, and alerts.
- Run developer journeys.

**Step 5 – Production release**

- Confirm capacity and migration gates.
- Deploy in waves or within a maintenance window.
- Monitor errors, latency, task completion, and plugin health.
- Halt rollout if any gate fails or telemetry goes stale.

**Step 6 – Recovery if needed**

- Freeze rollout.
- Identify whether the failure stems from the image, packages, config, migration, or providers.
- Choose rollback, roll-forward, degradation, or restore.
- Verify frontend/backend compatibility and data integrity.

**Step 7 – Closing the change**

- Record the version set, image digest, and migration state.
- Update changelogs and runbooks.
- Monitor post-release health.
- Create follow-up actions for remaining dependencies or technical debt.

## 22. Hands-On Lab: Upgrading a Staging Backstage Portal

Perform this on a separate branch and staging environment. Do not modify production during this lab.

### Part A – Inventory

1. Record Node.js, Yarn, and Backstage CLI versions.
2. List core, official plugin, and internal plugin packages.
3. Record the current lockfile and image digest.
4. Identify the backend system and plugin database migrations.
5. Build a compatibility matrix.

### Part B – Selecting the Version Set

1. Read release notes and changelogs for the target release.
2. Run the bump command with the existing CLI.
3. Review `package.json` and the lockfile.
4. Check peer dependencies.
5. Confirm there are no unplanned prereleases.
6. Document required API/config migrations.

### Part C – Build and Test

1. Install from the lockfile.
2. Run typecheck, lint, and unit tests.
3. Run integration tests for Catalog, TechDocs, Scaffolder, and auth.
4. Build frontend and backend.
5. Validate `app-config`.
6. Record the artifact and image digest.

### Part D – Staging Migration

1. Back up the staging database.
2. Run migrations per plugin/version instructions.
3. Verify startup and schedulers.
4. Verify entity ingestion, TechDocs publisher, and provider credentials.
5. Test a service creation template.
6. Run smoke tests and business journeys.

### Part E – Recovery Drill

1. Record the current and candidate image/package sets.
2. Simulate a plugin failure after the upgrade.
3. Freeze the rollout and determine the blast radius.
4. Choose between image rollback, disabling the plugin, or roll-forward.
5. Verify database/schema compatibility with the recovery target.
6. Re-run user journeys and verify data integrity.
7. Record recovery time and lessons learned.

### Record Sheet

| Item | Required Findings |
|---|---|
| Current release | Package set, runtime, image digest |
| Target release | Compatible package set and release notes |
| Toolchain | Node.js, Yarn, CLI |
| Plugins | Official/internal, owner, peer deps |
| Lockfile | Diff, immutable install |
| Tests | Typecheck, lint, unit, integration, build |
| Config | Schema validation and secret references |
| Database | Backup, migration, compatibility |
| Staging | Auth, Catalog, TechDocs, Scaffolder, integrations |
| Recovery | Rollback/roll-forward/disable/restore |
| Result | PASS / FAIL / INCONCLUSIVE and action items |

## 23. Completion Criteria

Learners complete this lesson when they demonstrate the ability to:

- Distinguish declared, resolved, and runtime versions.
- Explain why Backstage requires managing a compatible package set rather than forcing all packages to the same version.
- Inventory core, CLI, official/internal plugins, and the toolchain.
- Use the Backstage CLI version workflow with thorough review.
- Inspect peer dependencies and resolve conflicts deliberately.
- Verify Node.js, Yarn, and package manager compatibility.
- Evaluate backend system, plugin API, and config migrations.
- Identify database migrations, backups, and backward compatibility requirements.
- Create a compatibility matrix with `PASS`/`FAIL`/`UNKNOWN` statuses.
- Establish CI gates for install, typecheck, test, build, config, and security.
- Deploy to staging before production and verify developer journeys.
- Distinguish application rollback from database recovery.
- Maintain a runbook, owner, release evidence, and recovery target.
- Monitor dependency advisories and dependency drift.

Managing Backstage versions means managing the compatibility of the entire portal, not merely updating a single package. When release lines, lockfiles, toolchains, plugins, configs, and databases are verified together, the platform team can upgrade with control and trace the exact running artifact. A sound process always combines a version workflow, CI quality gates, staging validation, observed rollouts, and a tested recovery plan.

## 24. Official References

- [Keeping Backstage Updated](https://backstage.io/docs/getting-started/keeping-backstage-updated/) — release lines, `versions:bump`, Yarn plugin, and Upgrade Helper guidance.
- [Backstage Upgrade Helper](https://backstage.github.io/upgrade-helper/) — compare changes required between two releases.
- [Backstage CLI Commands](https://backstage.io/docs/tooling/cli/commands/) — list of CLI commands per current documentation.
- [Backstage v1.32.0 changelog](https://backstage.io/docs/releases/v1.32.0-changelog/) — notes the removal of `versions:check` and replacement with package manager deduplication tooling.
