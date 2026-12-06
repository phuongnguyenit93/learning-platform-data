# Evaluating API Stability and Frontend System Changes

In the `DEVOPS_BACKSTAGE` module, upgrading the portal is more than updating package versions. Backstage is composed of a frontend app, backend, plugins, API extensions, Catalog, TechDocs, identity providers, and integrations. A change in the frontend system or plugin APIs can impact routes, entity pages, component extensions, configuration, access control, and how plugins communicate with the backend. Therefore, before upgrading, evaluate API stability and the scope of frontend changes to select the right migration path.

This lesson walks through inventorying dependencies, classifying APIs by stability level, reading deprecations and migration notes, evaluating changes from the legacy frontend system to the new frontend system, building a compatibility matrix, testing compilation/runtime/behavior, and rolling out in stages. The goal is an evidence-backed upgrade where you know what is compatible, what needs migration, and which conditions allow rollback.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

- Distinguish package versions from the stability levels of APIs published by those packages.
- Identify public/stable, beta, alpha, internal, and deprecated APIs.
- Evaluate breaking changes across plugin APIs, backend APIs, config schemas, and frontend extensions.
- Assess the impact of frontend system changes on plugin registration, routes, and entity pages.
- Build a compatibility matrix across Backstage core, app, backend, and plugins.
- Read changelogs, release notes, migration guides, and deprecation warnings to define conversion steps.
- Design static, unit, integration, visual, and end-to-end tests before rollout.
- Deploy upgrades incrementally across environments, monitor errors, and define rollback boundaries.

## 2. Why Evaluate API Stability Before Upgrading?

A Backstage app typically includes many independently released packages. Plugins may consume APIs from `@backstage/core-plugin-api`, `@backstage/plugin-catalog-react`, `@backstage/frontend-plugin-api`, backend service APIs, or UI libraries. A package version bump does not mean every API inside it shares the same stability guarantee.

For example, a team upgrades a frontend plugin while an internal plugin still imports an unpublished implementation path. The build might fail because exports changed; or the build might pass while runtime behavior shifts due to different route or provider lifecycles. Looking only at version numbers risks missing those failures.

Evaluating API stability answers four questions:

1. Is the API currently used by the application publicly exported for external consumers?
2. What stability tier is the API in, and is it deprecated?
3. Which signatures, semantics, lifecycles, or contracts does the upgrade change?
4. Which consumers are affected, and what migration path and test evidence prove compatibility?

## 3. Classifying API Stability Levels

Within the Backstage ecosystem, read the API documentation, API reports, package exports, JSDoc tags, and release notes for the exact package and version. The tiers below provide an evaluation framework for upgrade planning:

| Level | Meaning in Usage | How to Handle on Upgrade |
|---|---|---|
| Public/stable | Published for consumers with clear compatibility expectations | Safe to build upon; still verify changelogs and breaking changes |
| Beta | API shape is fairly clear but may still change before stabilizing | Limit usage scope, pin versions, and check migration notes |
| Alpha/experimental | Under active development; contracts may change substantially | Isolate behind an adapter, avoid wide coupling, and plan replacements |
| Internal/private | Implementation detail, not a public contract | Do not depend on directly; replace with published APIs |
| Deprecated | May still exist but carries a warning or replacement guidance | Schedule migration before removal |

Some packages use API review/report tags such as `@public`, `@beta`, `@alpha`, and `@internal`; code may also include `@deprecated` in JSDoc. Exact conventions vary by package and tooling. Never infer stability solely from a package name or version number.

### 3.1. Stable Does Not Mean Unchanging Forever

Stable APIs can still change across major releases and may receive security fixes, behavioral corrections, or required migrations. "Stable" sets expectations around compatibility—it does not replace reading release notes and testing. In particular, public APIs can change runtime semantics without triggering TypeScript compiler errors.

### 3.2. Package Version and API Stability Are Two Distinct Axes

| Axis | Question | Example |
|---|---|---|
| Package version | Which release is installed? | Version in `package.json` and lockfile |
| API stability | At what level is the consumed contract protected? | Public, beta, alpha, internal, deprecated |
| Runtime compatibility | Can two components run together? | Do frontend and backend plugins share matching protocols/config? |
| Migration status | Have conversion steps been completed? | Is the old API still used, import updated, or legacy extension removed? |

A high-version package may still export alpha APIs; a low-version package may already provide a long-lived stable API. Record all four axes in your upgrade inventory.

```mermaid
flowchart TD
    A[Inventory app, backend, and plugins] --> B[Read API reports, changelogs, deprecations]
    B --> C[Compatibility matrix and migration owners]
    C --> D[Align dependencies and config]
    D --> E[Frontend/backend migrations]
    E --> F[Static, unit, integration, visual, and E2E tests]
    F --> G{Gates pass?}
    G -->|No| H[Hold, fix migration, or rollback]
    H --> E
    G -->|Yes| I[Staging then production rollout]
    I --> J[Observe and decide promotion]
```

## 4. Inventorying Backstage App Dependencies

Before making changes, capture a baseline:

- Backstage CLI and app/backend package versions.
- Direct and transitive `@backstage/*` packages.
- Internal and third-party plugins.
- Node.js, package manager, TypeScript, and React versions.
- Current frontend system and registered extensions/routes.
- Backend system, plugin routers, service APIs, and config schemas.
- Database migrations, caches, identity providers, and integration credentials.
- Custom components, themes, permission policies, and entity pages.

Example dependency inspection commands:

```bash
node --version
yarn --version
yarn backstage-cli --help
yarn why @backstage/core-plugin-api
yarn why @backstage/plugin-catalog-react
yarn why @backstage/frontend-plugin-api
yarn why @backstage/plugin-kubernetes
```

The `yarn why` commands reveal which dependencies pull in a package. If the repository uses npm or pnpm, use the corresponding commands. Only invoke commands supported by the installed CLI; run `--help` before executing version-bump or migration commands.

### 4.1. Distinguishing Direct and Transitive Dependencies

Direct dependencies are declared in the app or plugin's package manifest. Transitive dependencies are pulled in by other packages. A plugin might be built against version X of an API while the app resolves version Y due to the dependency tree or peer dependency mismatches.

Inspect:

- `package.json` of the app, backend, and internal plugins.
- The lockfile (`yarn.lock`, `package-lock.json`, or `pnpm-lock.yaml`) to see the actual installed versions.
- Peer dependency warnings during install.
- Duplicate package copies that could cause type identity or context mismatches.
- Package exports and API reports for imported packages.

Do not "fix" mismatches by manually deleting the lockfile. Use the package manager and the repository's dependency update workflow.

## 5. Reading Release Notes and Deprecation Signals

For every modified package, record:

1. Release notes and changelogs from the current version to the target version.
2. Breaking changes and migration guides.
3. Deprecated APIs, expected removal timelines, and replacement APIs.
4. Renamed config keys, changed defaults, or relocated settings.
5. Changes to peer dependencies and runtime requirements.
6. Changes to database schemas, backend services, or network protocols.
7. Security fixes and auth/permission behavior changes.

### 5.1. Creating a Deprecation Register

| Current API/Package | Stability Level | Signal | Replacement API | Consumer | Migration Deadline |
|---|---|---|---|---|---|
| Custom entity page extension | Deprecated (if confirmed in release notes) | Warning or migration guide | Corresponding route/extension in the new frontend system | `packages/app` | Before support is dropped in target version |
| Plugin import from internal path | Internal | Import path outside package exports | Public package export | Internal plugins | During current upgrade |
| Beta frontend extension point | Beta | API report tag | Stable API if available | Plugin team | Per adoption policy |
| Legacy config key | Deprecated | Schema warning | New config key | Backend deployment | Before release removing the key |

These rows illustrate how to structure the register, not a claim that a specific API is deprecated in every Backstage version. Only record an API as deprecated when confirmed by the changelog, JSDoc, or migration guide for the exact target version.

### 5.2. Prioritizing Deprecations

Prioritize by impact:

- **Critical:** API/config will be removed in the target version or prevents the app from booting.
- **High:** Alpha/internal API used across multiple plugins or on primary user paths.
- **Medium:** Beta/deprecated API with a clear migration path and limited scope.
- **Low:** Warnings with no runtime impact that can be scheduled for the next cycle per policy.

Never defer migrating an internal API simply because the current build passes. Implementation details can vanish without compatibility guarantees.

## 6. Evaluating Frontend System Changes

A Backstage frontend may be built on the legacy app/plugin model or the new frontend system. Prior to upgrading, determine which model the app uses and the migration scope required by the target release.

### 6.1. Legacy Frontend System

Legacy applications typically register plugins, API factories, route refs, and component extensions inside the app package. Entity pages are usually composed manually with layouts and routes.

Illustrative example:

```tsx
import { createPlugin, createRouteRef } from '@backstage/core-plugin-api';
import { createRoutableExtension } from '@backstage/core-plugin-api';

export const rootRouteRef = createRouteRef();

export const examplePlugin = createPlugin({
  id: 'example',
  routes: {
    root: rootRouteRef,
  },
});

export const ExamplePage = examplePlugin.provide(
  createRoutableExtension({
    name: 'ExamplePage',
    component: () => import('./components/ExamplePage'),
    mountPoint: rootRouteRef,
  }),
);
```

This illustrates the traditional plugin/route pattern; actual API signatures and imports must match the installed package version. In many apps, routes and component extensions are registered in `packages/app/src/App.tsx` or `EntityPage.tsx`.

### 6.2. New Frontend System

The new frontend system emphasizes composition through plugins, extensions, and blueprints rather than requiring the app to manually wire every component. Plugins declare extensions; the app configures or assembles those extensions declaratively.

Conceptual example of a new plugin:

```typescript
import {
  createFrontendPlugin,
  createRouteRef,
} from '@backstage/frontend-plugin-api';

const rootRouteRef = createRouteRef();

export const exampleFrontendPlugin = createFrontendPlugin({
  pluginId: 'example',
  routes: {
    root: rootRouteRef,
  },
});
```

This snippet illustrates the API shape of the new frontend plugin system; exact structures for extensions, pages, blueprints, and app registration must follow the documentation for your specific Backstage version. Do not copy a new snippet into a legacy app without following the migration guide.

### 6.3. Frontend Surfaces to Evaluate

| Surface | Compatibility Question |
|---|---|
| Plugin registration | How are plugins initialized and discovered? |
| Route refs | Have route paths, mount points, or route bindings changed? |
| Entity page | Are entity content/cards/tabs composed via legacy APIs or new extensions? |
| API factories | Are API dependencies and service refs still provided correctly? |
| App configuration | Do plugins/extensions read the same config keys and schemas? |
| Identity/permissions | Do sign-in resolvers, permission checks, and user context preserve semantics? |
| UI components | Have themes, design tokens, MUI/React compatibility, or layouts changed? |
| Routing/navigation | Do deep links, sidebar items, route params, and external links still work? |
| Error boundaries | Does a plugin error stay isolated or crash the entire app? |
| Lazy loading | Do dynamic imports and chunk splitting work after building? |

### 6.4. Do Not Conflate Frontend Migration with Backend Migration

The frontend system may change how UI is composed while backend plugin APIs stay compatible; conversely, backend service APIs can change even when frontend pages stay untouched. Separate frontend and backend workstreams, yet maintain a unified release compatibility matrix so a new app never calls an old backend using an unsupported contract.

## 7. Evaluating Plugin APIs and Extension Contracts

Third-party and internal plugins are frequent sources of unstable dependencies.

### 7.1. Checking Public Exports

Prefer importing from published package entry points:

```typescript
// Preferred: package-exported API
import { createApiRef } from '@backstage/core-plugin-api';

// Avoid: importing directly from an unpublished implementation path
// import { InternalApiRef } from '@backstage/core-plugin-api/src/...
```

Importing internal paths creates tight coupling to source structure. When a package reorganizes build outputs or `exports`, consumers can break even though the public API remains intact.

### 7.2. Checking Extension APIs

For each plugin, document:

- Plugin ID and package version.
- Required API refs and service refs.
- Exported route refs and component extensions.
- Extension points the plugin provides or consumes.
- Config schemas and permission requirements.
- Frontend system compatibility.
- Backend endpoint and service dependencies.
- API stability tags and deprecation status, if any.

Do not rely solely on TypeScript compilation. An extension can compile cleanly yet no longer be wired into the app composition, causing a tab to vanish at runtime.

### 7.3. Internal Plugins Should Use Adapter Boundaries

If an internal plugin must use a beta API or a frequently changing API, isolate that dependency behind a thin adapter. Business components consume a stable internal interface; only the adapter translates to the Backstage API.

Benefits:

- Fewer files require changes when the API changes.
- The adapter can be unit tested independently with mocks.
- Swapping a beta API for a stable API becomes straightforward.
- Internal dependencies leaking into other packages are easier to spot.

Do not build an adapter merely to hide an internal API without a replacement plan. Every adapter requires an owner, tests, and a deprecation target.

## 8. Compatibility Matrix for an Upgrade

Example where an app is migrating from traditional frontend composition to the new frontend system while upgrading Catalog and Kubernetes plugins:

| Component | Current | Target | Risk | Required Evidence |
|---|---|---|---|---|
| Backstage app | Legacy frontend system | New frontend system or supported transition state | Plugin/route composition changes | App build, route tests, smoke tests |
| Catalog plugin | Current version | Version compatible with new core | Entity page extensions/APIs changed | Catalog entity page and relation tests |
| Kubernetes plugin | Current frontend/backend packages | Compatible package pair | Backend/frontend APIs, annotation mapping | Workload tab, RBAC, cluster queries |
| Custom plugin | Uses legacy extensions | Uses target extension contract | Import/API stability and lifecycle | Compile, unit, integration, runtime |
| Identity | Current sign-in provider | Compatible provider/config | User identity or permission context changes | Login, group resolution, authorization tests |
| TechDocs | Current backend/publisher | Target backend/frontend plugin | Config/publisher/storage compatibility | Generate, publish, serve, permission tests |
| Config | Current keys/schema | New config schema | Keys renamed or defaults changed | Config validation and staging boot |

Every row needs an owner, migration action, test evidence, and rollback plan. Never mark a component "compatible" simply because the package manager succeeded in installing dependencies.

## 9. Phased Upgrade Evaluation Process

### Phase 1 — Baseline and Scope

1. Select the target version and document the rationale for upgrading.
2. Record the current commit, lockfile, and running build artifacts.
3. Run a baseline build/test to separate pre-existing failures from new ones.
4. Inventory packages, plugins, frontend system, and backend services.
5. Lock the change scope: patch/minor/major, frontend migration, or plugin-only.

**Gate 1:** Reproducible dependency inventory and baseline build/test exist.

### Phase 2 — API Stability Review

1. Read release notes and changelogs for every key package.
2. Locate deprecated, alpha, beta, and internal APIs used by the app.
3. Cross-check package exports/API reports and migration guides.
4. List affected internal consumers, third-party plugins, and app configs.
5. Classify severity and assign migration owners.

**Gate 2:** Zero breaking changes remain without an owner or migration path.

### Phase 3 — Dependency Alignment

1. Select a compatible version set per release guidance.
2. Update package manifests by related groups.
3. Update the lockfile using the package manager.
4. Check peer dependencies, duplicate packages, and Node/React/TypeScript requirements.
5. Never force a package to a newer version if peer dependencies do not yet support it.

**Gate 3:** Dependency tree installs cleanly with zero unresolved peer conflicts.

### Phase 4 — Frontend Migration

1. Pick a small-scope plugin/page as a pilot.
2. Migrate route and plugin registration per the migration guide.
3. Migrate custom entity page extensions and API factories as needed.
4. Verify app config, identity, permissions, and theme.
5. Verify whether legacy plugins still work or require adapters/migration.

**Gate 4:** Routes, navigation, entity pages, and plugin extensions render accurately in staging.

### Phase 5 — Backend and Config Compatibility

1. Verify backend plugin/service APIs and endpoint contracts.
2. Validate configuration against the target version's schema.
3. Run database migrations in the required sequence.
4. Verify auth, permissions, storage, and external integrations.
5. Ensure the new frontend and backend remain compatible across the rollout window.

**Gate 5:** Backend startup, health checks, auth, and integration tests pass.

### Phase 6 — Release and Observation

1. Deploy to staging using immutable artifacts.
2. Run smoke, functional, visual, and end-to-end tests.
3. Run a canary or phased rollout across environments/replicas if architecture allows.
4. Monitor error rates, latency, frontend exceptions, and backend dependency failures.
5. Promote once all guardrails pass.

**Gate 6:** Operational evidence and promote/hold/rollback decisions are recorded.

## 10. Pre-Upgrade Compatibility Testing

### 10.1. Static Checks and Builds

Commands vary by package manager and repository:

```bash
# Install dependencies from the lockfile
yarn install --frozen-lockfile

# Run typechecking and linting per workspace scripts
yarn tsc
yarn lint

# Run unit tests
yarn test

# Build frontend/backend per repository scripts
yarn build:all
```

Script names vary across Backstage repositories and package managers. Inspect `scripts` in workspace `package.json` files before running. With Yarn Berry, use the matching install mode (e.g., `--immutable`); with npm or pnpm, use the tool's frozen lockfile option. Do not copy commands blindly and assume the repository defines `build:all`.

### 10.2. API Contract Testing

For internal plugins, test that:

- API refs resolve from the app context.
- API methods return expected data types and error semantics.
- Permission checks allow and deny users accurately.
- Config schemas accept valid configs and reject invalid ones.
- Backend endpoints preserve contracts consumed by the frontend.
- Plugins handle API unavailability, timeouts, and partial responses gracefully.

If backend and frontend deploy independently, test both combinations active during the rollout window—new frontend with old backend, and old frontend with new backend—if the architecture allows them to coexist.

### 10.3. Frontend Behavior Testing

Verify at minimum:

- App startup and navigation rendering.
- Catalog entity pages, overview cards, tabs, and deep links.
- Search, filters, pagination, and route parameters.
- Plugin lazy loading and error boundaries.
- Sign-in, sign-out, session expiration, and user/group mapping.
- Permission-based UI visibility and backend authorization.
- Theme, responsive layout, accessibility, and clean browser console.
- No unexpected 401/403/404/5xx API calls.

### 10.4. Visual Regression and End-to-End Testing

Before-and-after screenshots help catch layout shifts, but do not replace functional tests. E2E tests should traverse critical user journeys: signing in, opening an entity, viewing TechDocs, opening the Kubernetes tab, creating or viewing a template, verifying permissions, and signing out.

Run tests in a browser against a production-like staging environment using varied fixtures and user roles. Do not test only with an admin account, as that can mask permission errors affecting regular developers.

## 11. Verifying Config Schemas and Backend Compatibility

Backstage config is a contract distinct from TypeScript APIs. Packages can rename keys, alter structures, or change defaults. Check:

- `app-config.yaml` and environment overlays.
- Config schemas provided by plugins and backend packages.
- Secret references and environment variable names.
- Proxy endpoints, target URLs, and auth headers.
- TechDocs publisher and storage settings.
- Kubernetes cluster locators and auth providers.
- Identity providers, sign-in resolvers, and permission policies.
- Backend plugin registrations and service dependencies.

Run config validation using the CLI/tooling of the exact Backstage version. Never place real secrets in test or committed config files. If an old config key is deprecated, maintain compatibility keys during the transition window if the migration guide permits, then remove the old key in a separate release.

## 12. Safe Frontend/Backend Rollout

### 12.1. Separating Frontend and Backend Artifacts

Frontend bundles and backend servers can be built and deployed on different cadences. Ensure API contracts remain compatible between them throughout rollout. If a new frontend calls an endpoint absent from the old backend, do not deploy the frontend first unless guarded by a feature flag or fallback.

A typically safe sequence:

1. Deploy a backend supporting both old and new contracts.
2. Verify health, auth, and new endpoints.
3. Deploy the new frontend consuming the new contract.
4. Observe client errors and backend metrics.
5. Once the rollback window closes, remove the old contract in a subsequent release.

If a change is incompatible and cannot be supported concurrently, plan a maintenance cutover or use an appropriate `Recreate` strategy. Never assume `Rolling Update` automatically preserves API contract compatibility.

### 12.2. Canary / Gradual Rollout

If the portal runs multiple replicas or supports traffic splitting, expand exposure gradually. Monitor:

- Frontend uncaught exceptions and failed chunk loads.
- API 4xx/5xx rates per endpoint and plugin.
- Backend latency, timeouts, and connection pools.
- Login failures and permission denials.
- Catalog, TechDocs, and Kubernetes plugin availability.
- Page load performance and user journey success rates.

A new frontend bundle may be cached in CDNs or browsers; ensure asset versioning and compatibility when frontend and backend rollouts are staggered. If rolling back the frontend, the backend must still support the older bundle during the rollback window.

### 12.3. Database Migrations

If a plugin or backend upgrade requires database migrations, read migration notes and evaluate compatibility. For additive migrations, use expand–migrate–contract. For destructive or irreversible migrations, establish backups, rehearsals, downtime budgets, and rollback/roll-forward plans. Rolling back an image does not undo database schema changes.

## 13. Monitoring and Deciding Promote / Hold / Rollback

| Signal | Promote | Hold | Rollback/Abort |
|---|---|---|---|
| Frontend runtime errors | Within baseline/SLO | Slight increase or insufficient sample | Sharp spike impacting core flows |
| API errors/latency | Within guardrails | Regression needing investigation | Hard threshold breach or outage |
| Auth/permissions | Login and authorization accurate | Minor unclear group mismatch | Incorrect user permissions or portal lockout |
| Plugin availability | Critical plugins operational | Minor plugin error with workaround | Catalog, identity, or core portal broken |
| Config/migration | Schema and migration pass | Migration running/unvalidated | Data corruption or unrecoverable config |
| Frontend assets | Bundles and lazy chunks load properly | CDN propagation incomplete | Widespread chunk 404s or version mismatch |

Do not promote solely because containers report healthy. Verify user journeys and core integrations. Record the release ID, package versions, commit, config revision, test evidence, and decision maker.

## 14. Rollback and Its Boundaries

Categorize rollbacks explicitly:

- **Frontend rollback:** restore the previous bundle/container and ensure CDNs/caches do not retain references to deleted assets.
- **Backend rollback:** revert to an artifact compatible with the currently served frontend.
- **Plugin rollback:** only when the older plugin version remains compatible with current core, backend, and config.
- **Config rollback:** restore previous keys/values without exposing secrets in logs or commits.
- **Database recovery:** reverse migration, restore, or roll-forward; decided separately from image rollback.

Before rolling back, verify which frontend bundles are cached, which backend contracts changed, and how far database migrations progressed. An uncoordinated rollback can leave an old app calling new APIs or a new app calling an old backend.

### 14.1. Rollback Matrix

| Incident | Priority Action | Post-Rollback Checks |
|---|---|---|
| Frontend route/plugin missing | Restore frontend artifact or extension config | Deep links and entity pages work |
| Plugin API compilation fails | Revert dependency/plugin migration or complete adapter | Typecheck, build, and unit tests pass |
| Backend endpoint 5xx | Roll back backend if contract remains compatible | Both old and new frontends work per matrix |
| Incorrect auth/permissions | Revert policy/config; revoke any exposed tokens | Login and access control accurate |
| Invalid config schema | Restore known-good config revision | Backend boot and plugin health pass |
| Database migration failure | Halt rollout; evaluate restore vs. roll-forward | Schema and data invariants verified |
| Frontend chunk cache failure | Restore asset version and cache policy | Zero chunk 404s across new and old browsers |

## 15. Practical Walkthrough: Migrating an Internal Plugin to the New Frontend System

### Context

The portal includes an internal `service-health` plugin that displays health status on entity pages. It uses core API refs, registers routes under the legacy model, and is manually wired into `EntityPage.tsx`. The organization wants to migrate the app to the new frontend system following the migration path for its Backstage release.

### Step 1 — Inventory

1. Record app, backend, Catalog plugin, and `service-health` plugin versions.
2. Search all imports from `@backstage/*` and identify any internal paths.
3. List route refs, entity page extensions, API factories, and config keys.
4. Check whether the plugin uses alpha, beta, or internal APIs.

### Step 2 — API Review

1. Read release notes and migration guides for the target frontend system.
2. Inspect API reports and JSDoc deprecations.
3. Build a deprecation register mapping old APIs to new APIs.
4. Identify parts suitable for an adapter versus requiring rewrites.

### Step 3 — Pilot Migration

1. Create a dedicated branch for `service-health`.
2. Migrate plugin registration and extensions per the target release API.
3. Keep business logic and API contracts independent from UI composition.
4. Write tests for entity routes, API loading, permissions, and error states.

### Step 4 — Compatibility Testing

1. Build app/frontend and backend.
2. Run unit and integration tests.
3. Run E2E tests as a user in the `payments` group and as an unauthorized user.
4. Verify the entity page renders correctly and deep links do not change unexpectedly.
5. Verify frontend/backend compatibility under staggered deployments.

### Step 5 — Staging Rollout

1. Deploy a compatible backend first if the migration requires it.
2. Deploy the new frontend to staging.
3. Monitor runtime exceptions, failed API calls, and page loads.
4. Compare UI screenshots and user journeys against the baseline.
5. Record the promote/hold/rollback decision.

### Step 6 — Production and Cleanup

1. Deploy within the release window per rollout policy.
2. Monitor dashboards throughout the rollback window.
3. Once stable, remove legacy routes, extensions, and deprecation adapters in a separate release.
4. Update the dependency inventory, runbook, and plugin ownership records.

**Completion gate:** The plugin works under the target frontend system; API imports use only approved public exports; entity pages, auth, permissions, and deep links pass; rollback evidence is documented; and no unexempted legacy dependencies remain.

## 16. Pre-Upgrade API and Frontend Checklist

### API Stability

- [ ] Package versions and API stability levels recorded for consumed APIs.
- [ ] Public/stable, beta, alpha, internal, and deprecated usages identified.
- [ ] Release notes, changelogs, API reports, and migration guides read.
- [ ] Internal implementation path imports avoided wherever public exports exist.
- [ ] Each deprecation has a consumer, owner, replacement, and deadline.
- [ ] Internal plugins include adapters/tests for volatile APIs.

### Frontend System

- [ ] Determined whether the app uses the legacy or new frontend system.
- [ ] Inventoried plugin registrations, routes, route refs, and entity page extensions.
- [ ] Checked API factories, config, identity, permissions, and theme.
- [ ] Identified plugins incompatible with the target frontend system.
- [ ] Migrated per the exact release guide; avoided ad-hoc pattern mixing.
- [ ] Verified lazy loading, deep links, error boundaries, and assets.

### Dependencies, Config, and Backend

- [ ] App, core, frontend, backend, and plugin versions aligned per release guidance.
- [ ] Lockfile and peer dependencies free of unresolved conflicts.
- [ ] Node.js, package manager, React, and TypeScript satisfy requirements.
- [ ] Config schemas and secret injection validated.
- [ ] Backend endpoints and database migrations have compatibility plans.
- [ ] Identity provider and permission policies tested.

### Release and Recovery

- [ ] Baseline build/test and artifact digests recorded.
- [ ] Unit, integration, visual, and E2E tests pass.
- [ ] Staging user journeys pass across multiple roles.
- [ ] Dashboards track frontend exceptions, API errors, latency, and plugin health.
- [ ] Frontend/backend rollout order defined.
- [ ] Rollback matrix covers asset caches, config, plugins, and databases.
- [ ] Owner, release decision, and rollback window assigned.

Evaluating API stability and frontend changes prior to upgrading helps teams understand which contracts can be trusted, which require migration, and which are mere implementation details. Combine API inventories, deprecation registers, compatibility matrices, and realistic user testing. Migrate the frontend system along the exact version's migration path, align dependencies and config, deploy backend and frontend in compatible order, and promote only once plugins, identity, entity pages, and critical user journeys function properly. Rollback plans must cover bundles, backend, config, and data—not just reverting an old container image.
