# Choosing Application-Scope Customization Instead of Modifying Backstage Core

## Learning Objectives

After this lesson in the **Architecture** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Distinguish between **Backstage core**, the **organization's Backstage application**, **plugins**, **backend modules**, and **extension points** to determine where changes belong.
2. Select the smallest-scope customization mechanism that satisfies the requirement: configuration, Catalog/TechDocs/Template content, app plugin composition, frontend extensions, backend modules, or custom plugins.
3. Analyze why modifying core code directly or forking Backstage raises upgrade, testing, and maintenance costs.
4. Apply a repeatable decision process to requests such as UI branding, adding Catalog sources, creating Scaffolder actions, DevOps integrations, identity management, and authorization.
5. Establish evaluation and testing criteria so customizations remain secure, upgradeable, and clearly owned.

## 1. Why Choose the Right Customization Point?

An organization builds a developer portal using **Backstage**. The portal uses the **Software Catalog** to look up software and ownership metadata, **Software Templates** to scaffold services from templates, **TechDocs** to distribute documentation, plus plugins integrating CI/CD, observability, and identity management. Sooner or later, the organization will want to change what Backstage provides out of the box.

For example, the platform team receives requests such as:

- Rename the portal display title to "Engineering Hub" and apply brand colors.
- Display a "Latest Build" card on Component pages.
- Sync users and groups from an internal HR source.
- Add a naming-standard check to Software Templates.
- Add an approval page for staging environment provisioning.
- Hide dangerous actions based on the user's actual permissions.

An approach that quickly accumulates technical debt is opening package sources inside `node_modules`, editing standard plugin files, or maintaining a fork of all of Backstage. Initially this may feel fast, but every version upgrade forces you to reconcile internal edits, dependency conflicts, and changing framework assumptions.

Backstage's architecture already provides **intentional extension points**. This lesson focuses on picking the right extension point—solving requirements at **the layer owned by the application team**, and considering upstream changes only after verifying supported APIs cannot fulfill them.

**Operational principle:** prefer a solution that satisfies the requirement with the smallest edit scope, clear contracts, testability, and zero reliance on Backstage's internal implementation details.

## 2. Defining Boundaries: Core, App, Plugins, and External Systems

In Backstage architecture, there are several key conceptual layers:

| Layer | Who typically develops/owns it? | Responsibilities | Should it be edited directly to personalize the portal? |
| --- | --- | --- | --- |
| **Core** | Upstream Backstage project | Frontend/backend foundation, shared APIs, libraries, and extension mechanisms | Usually no; consume published APIs/extensions |
| **App** | Organization's platform team | Assembling plugins, deployment config, branding, routes, permissions, themes, and integrations | Yes; this is where the portal is customized for the organization |
| **Plugins, modules** | Backstage, community, or internal teams | Delivering specific features and connection points: Catalog, Scaffolder, TechDocs, CI, CD... | Yes; install, configure, extend, or author internal packages |
| **External DevOps systems** | Teams owning Git/CI/CD/IAM/Cloud/Kubernetes | Authoritative data sources and actual operations | Integrate via controlled APIs; modify source systems per their own responsibilities |

"Do not modify core" **does not mean "do not write code."** In fact, a useful portal often requires substantial custom code: frontend plugins, backend modules, policies, template actions, API clients, or brand-new backend plugins. The difference is that custom code lives in packages owned by the organization and connects to Backstage via supported extension interfaces.

### 2.1. Recommended Architectural Model

~~~mermaid
flowchart TB
  A["Organizational requirement"] --> B["Backstage App<br/>config / composition / UI branding"]
  B --> C["Plugins & extensions<br/>Catalog, Templates, TechDocs, custom plugins"]
  C --> D["Backstage Core APIs<br/>Frontend, Backend, Services"]
  C --> E["Backend modules<br/>Extension points"]
  E --> D
  C --> F["Git / CI / CD / IAM / Cloud / Kubernetes"]
  E --> F

  style D fill:#e8edf3,stroke:#687a8d,color:#202a35
~~~

The diagram illustrates **dependency relationships**. The app selects and wires plugins; plugins, extensions, and modules consume core APIs; integrations call DevOps systems. Because extension points are public contracts, organizational code never needs to reach into core implementations. Depending on your Backstage version, the new frontend and legacy frontend wire plugins differently; always inspect app startup code and version-matched documentation before applying syntax.

### 2.2. Asking "Who Owns the Change?"

For the requirement "the Component page must display the currently running version," separate concerns:

- **Catalog metadata:** identifies the Component and its owner; not the source of truth for runtime versions.
- **Portal UI:** decides where and how the information is rendered.
- **Backend integration/API client:** fetches data from the authoritative source and checks permissions.
- **CD/runtime:** holds the actual deployed version state.

If you try to stuff runtime state into Catalog core by editing the default processor, you both widen your change footprint and risk stale data. It is usually far cleaner to use a plugin/card querying CD/Kubernetes and mount it on the Component page for the current entity.

## 3. Customization Ladder: From Lightweight Config to Heavy Code Ownership

Not every level below is strictly linear: the right choice depends on the **type of change** (content, UI, workflow, backend, or infrastructure). Still, this ordering helps find the right approach before considering a fork:

| Level | Mechanism | When to use | Ownership / maintenance cost |
| --- | --- | --- | --- |
| 1 | **Public configuration** of app/plugins | URLs, integrations, providers, portal title, supported feature toggles | Low |
| 2 | **Data and content** | `catalog-info.yaml`, annotations, owners, Software Templates, TechDocs | Low; requires data governance |
| 3 | **Composing existing plugins/features** | Adding pages, cards, integrations, routes, or official modules | Low to medium |
| 4 | **Frontend extensions/overrides** | Customizing themes, layouts, cards, or UI behavior via supported APIs | Medium |
| 5 | **Backend modules via extension points** | Catalog Entity Providers/Processors, Scaffolder actions, search collators, plugin-supported custom integrations | Medium |
| 6 | **Custom plugins or services** | A new business capability with its own UI/API/data/lifecycle | Medium to high |
| 7 | **Replacing core services or broad extensions** | Need to swap a shared mechanism with a supported override API | High; impacts many plugins |
| 8 | **Forking/patching upstream core** | No suitable extension point exists; genuine framework bug or missing core capability | Very high; last resort |

A single feature may combine multiple levels. For instance, "self-service internal repository creation" might use a Software Template (level 2), a custom action in a backend module (level 5), an internal provisioning API (level 6, outside Backstage), and a result card (level 4). What matters is placing each piece at its proper ownership point so parts upgrade independently.

### Signs Your Approach Is Over-Scoped

- Changing a UI label leads to modifying Catalog backend source code.
- A local plugin customization requirement ends up replacing the entire auth service.
- Displaying a build number requires altering core schemas or writing runtime fields onto every entity.
- Adding a Template action requires maintaining a fork of Scaffolder.
- The organization copies files from `node_modules/@backstage/...` into source control to edit them directly.

Those signs indicate you should revisit configuration APIs, extension points, or the plugin model.

## 4. A Repeatable Decision Workflow

~~~mermaid
flowchart TD
  Q["Customization request"] --> C{"Built-in configuration<br/>or content option exists?"}
  C -- "Yes" --> A["Update config / metadata / template / docs"]
  C -- "No" --> P{"Supported plugin/module<br/>already exists?"}
  P -- "Yes" --> I["Install and configure plugin/module"]
  P -- "No" --> U{"UI or composition<br/>change only?"}
  U -- "Yes" --> F["Frontend extension / override"]
  U -- "No" --> X{"Existing plugin exposes<br/>suitable extension point?"}
  X -- "Yes" --> M["Backend module"]
  X -- "No" --> N{"Standalone capability wrappable<br/>as API/plugin?"}
  N -- "Yes" --> G["Custom plugin / adapter / service"]
  N -- "No" --> R["Propose upstream API/issue<br/>evaluate controlled fork"]
~~~

Read the diagram through the lens of responsibility:

1. **Clarify expected outcome and data source:** changing presentation or changing processing behavior? Who is authoritative if data disagrees?
2. **Check built-in capabilities:** does the existing plugin offer config, extension inputs, hooks, backend modules, or integrations?
3. **Pick the smallest change site:** a template edit in a docs repo or a new backend action? A frontend card or a new API?
4. **Verify security boundaries:** where do tokens live, who authenticates, and who approves tasks?
5. **Measure maintenance cost:** code we own, packages involved, API stability, upgrade impact.
6. **Document the decision and verification:** success cases, failure cases, rollback, and test strategy.

**Do not default to building a custom plugin for every request.** If an existing plugin already offers extension inputs or extension points, using them cuts custom code surface.

## 5. Customize Configuration and Content First

### 5.1. App Configuration

Backstage uses configuration files such as `app-config.yaml` and environment-specific configs. A simple portal example:

~~~yaml
app:
  title: Engineering Hub
  baseUrl: https://developer.example.com

organization:
  name: Example Engineering

backend:
  baseUrl: https://developer.example.com
~~~

This is an **example of configuration scope**, not a complete production deployment config. Frontend and backend URLs must match your reverse proxy and real deployment layout. Plugins define their own config keys; only use keys matching the schema of your installed version.

If the requirement is simply "change the display title," editing `app.title` is far better than modifying core UI. However, replacing logos or custom branding themes may require frontend extensions/theme overrides; do not assume every visual detail has a YAML key.

**Security note:** Backstage distinguishes backend-only configuration from configuration exposed to the frontend. Never treat YAML files as a safe place to hardcode access tokens. Use proper secret/environment variable mechanisms, restrict privileges, and audit what configuration reaches the browser.

### 5.2. Software Catalog Metadata

For the request "every service must display its owner and pipeline link," first check whether the entity model and annotations already express the info.

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: Payment processing API
  annotations:
    example.com/ci-project: "payments/payment-api"
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: commerce
~~~

This example illustrates an organization-controlled annotation key; an integration/plugin must read `example.com/ci-project` for the pipeline link to render. Never use the `backstage.io/` prefix for custom annotations, as that namespace belongs to Backstage. `spec.owner` is **ownership metadata**, not a deployment authorization rule.

If you want to add entity sources from a Git provider, CMDB, or group sync, consider a **Catalog Entity Provider** or **Processor** registered via a backend module before altering core schemas or core processing. Modifying core entity validation rules risks breaking multiple plugins; Backstage documentation advises caution when relaxing or altering those rules.

### 5.3. Templates and TechDocs

For "every Spring Boot service must include a standard Dockerfile and CI pipeline," update the skeleton and steps in a Software Template instead of modifying the Scaffolder engine. For "add incident runbooks," place docs in the repo and configure TechDocs publishing.

These changes bring clear advantages: easy pull request review, versioning alongside the repo, clean rollbacks, and zero changes to Backstage's core mechanics.

Only when built-in actions cannot perform a needed step (e.g., an internal namespace-provisioning API with a custom contract) should you build a **custom Scaffolder action** and register it via a backend module.

## 6. Customizing the Frontend: Pages, Routes, Themes, and Extensions

Backstage's new frontend architecture is built on **extensions**, **extension blueprints**, **utility APIs**, **route bindings**, and **extension overrides**. The organization's app composes extensions into a UI tree. This is the right scope when changing presentation or interactive flows.

| Requirement | Commonly appropriate option |
| --- | --- |
| Add a platform introduction page | Page/extension in the app or a frontend plugin |
| Show a CI status card on Component pages | Use a supported CI plugin; configure extensions/inputs or entity-scoped cards |
| Customize theme, sidebar, or page layout | App customization, frontend extensions, or overrides |
| Replace a shared API client | Override the Utility API implementation via supported extension points |
| Brand-new feature with dedicated screens | Build a frontend plugin; add a backend plugin if server processing is needed |

In the new frontend, Backstage documentation steers teams toward installing plugins/features and customizing extensions through configuration or overrides. The app composes them without stuffing every edit into one giant `App.tsx`.

Illustrative snippet wiring a local plugin into the frontend using `createApp`:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import { teamDashboardPlugin } from './plugins/teamDashboard';

// Local features can be registered explicitly with the app.
// Other plugins may be discovered automatically per configuration.
const app = createApp({
  features: [teamDashboardPlugin],
});

export default app.createRoot();
~~~

In this example, `teamDashboardPlugin` is a hypothetical organization-authored plugin, not a built-in Backstage package. How this plugin is created and exported must follow the **frontend system** of your actual version. For legacy frontend apps, the approach may be wiring routes, APIs, and components in `App.tsx` or matching app files; do not blindly copy new-architecture examples into a legacy app.

### When to Use an Extension Override?

Use an override when an existing extension lacks sufficient configuration or inputs for the needed change, and the override API can address it cleanly in a small scope. Overrides can adjust an extension's factory, inputs, or outputs rather than copying an entire plugin implementation.

Before overriding:

- Verify the extension's ID, inputs, outputs, and overridability on the **running version**.
- Preserve original behavior if you only need to add a card or wrapper.
- Test routing, accessibility, permissions, and interoperability with other plugins.
- Document why the override exists so a future upgrade can remove it once upstream adds support.

Overrides are useful public APIs, yet still carry compatibility responsibility; therefore, if a simple change is already supported via configuration, configuration is usually better.

## 7. Customizing the Backend: Modules and Extension Points

Backstage's new backend organizes functionality into **backend plugins**, **modules**, and **core services**.

- **Plugins** provide standalone backend capabilities, such as Catalog or Scaffolder.
- **Modules** extend **a target plugin** (or supported module within the same scope) via **extension points**. They are installed in the same backend instance as the plugin being extended.
- **Extension points** are interfaces published by a plugin to accept additional providers, processors, actions, or other customizations.
- **Core services** provide logging, config, database, HTTP router, authentication, and shared capabilities; overriding a service has broader blast radius than a feature module.

Modules initialize before the target plugin to register extension hooks at startup. Do not treat an extension point as an arbitrary dynamic update API after the plugin has started, unless the specific contract explicitly permits it.

### 7.1. Example: Adding a Scaffolder Action Without Modifying Scaffolder

Suppose the platform team wants a `company:name:check` action to validate service naming patterns. Instead of modifying Scaffolder plugin source code, the organization builds a backend module and registers the action via `scaffolderActionsExtensionPoint`.

Minimal TypeScript example using the modern backend system:

~~~ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import {
  createTemplateAction,
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node';

const companyNameRulesModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'company-name-rules',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ scaffolder }) {
        scaffolder.addActions(
          createTemplateAction({
            id: 'company:name:check',
            description: 'Validate internal service names',
            schema: {
              input: {
                name: z => z.string().min(3).max(63),
              },
            },
            async handler(ctx) {
              if (!/^[a-z][a-z0-9-]*$/.test(ctx.input.name)) {
                throw new Error(
                  'Name must use lowercase letters, digits and hyphens',
                );
              }
              ctx.logger.info('Service name passed validation');
            },
          }),
        );
      },
    });
  },
});

export default companyNameRulesModule;
~~~

If packaged as an internal module named `@internal/plugin-scaffolder-backend-module-name-rules`, the organization's backend can install it by registering the feature:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@internal/plugin-scaffolder-backend-module-name-rules'),
);

// Other application plugins and services...
backend.start();
~~~

The `@internal/...` package names are illustrative only; the module must actually exist and be declared as a dependency. Avoid registering duplicate plugins if backend startup already adds that feature. In a template, the step invoking the action can be written as:

~~~yaml
steps:
  - id: validate-name
    name: Check service name
    action: company:name:check
    input:
      name: ${{ parameters.name }}
~~~

This YAML snippet is **a single step inside a Software Template**, not a complete template; the template needs a `name` parameter and other required fields. The example action only validates a name and does not grant permissions or provision resources. If an action calls sensitive APIs, it must enforce backend and target-system authentication/authorization, manage secrets, apply timeouts, and handle retries properly.

**Compatibility note:** Backstage releases moved the `scaffolderActionsExtensionPoint` export from `@backstage/plugin-scaffolder-node/alpha` to the main `@backstage/plugin-scaffolder-node` export. Always cross-check dependency versions; do not copy old imports if the current package changed its API.

### 7.2. Custom Catalog Providers or Processors

To ingest entities from an internal CMDB API, use a backend module attached to Catalog via the appropriate extension point. A Catalog provider can fetch entities and emit updates; a processor suits validating, transforming, adding relations, or enriching entities within the Catalog pipeline.

You do not need to modify core merely to:

- Register additional entity sources from internal systems.
- Add relations computed by a processor.
- Attach organization-specific annotations.
- Add metadata emission logic at published extension points.

Conversely, changing the meaning of foundational fields like `metadata.name` or `spec.owner` can break assumptions across community plugins; if core validation rules or entity models must change, evaluate compatibility risks beforehand.

## 8. When Should You Build a Custom Plugin or Service?

A **custom plugin** is the right choice when a requirement introduces a distinct capability with an independent UI/API and lifecycle, or when existing plugins lack suitable extension points. Examples:

- An internal portal page managing environment provisioning requests with approval state and auditing.
- A feature displaying aggregated service quality scores from an internal quality system.
- A custom organizational API pulling DevOps tool data with per-team authorization.
- A sandbox creation workflow featuring idempotency, quotas, and TTL-based cleanup.

Common package split:

| Component | Role |
| --- | --- |
| Frontend plugin | Pages, cards, UX, links to Catalog entities |
| Backend plugin | HTTP endpoints, business logic, database connections, or external APIs |
| Node/common library (when needed) | Shared types, API contracts, clients, or reusable code |
| Backend module (if extending another plugin) | Plugs capabilities into a target plugin's extension point |
| DevOps source | Actually runs CI, provisions, deploys, or owns state |

Do not turn a backend plugin into a "backdoor" calling cloud APIs with an all-powerful account. Separate contracts clearly: who can call the endpoint, who is allowed to mutate resources, which tasks require approval, which status source is authoritative, and how partial failures are reported.

If a community plugin already supports most of the functionality, consider building a small **adapter** or **extension** wrapping the standard API rather than copying the entire plugin. Copying plugin source into your own repo turns all bug fixes, security patches, and upgrades into the platform team's burden.

## 9. Concrete Scenarios and How to Choose Scope

### Scenario A — Changing UI Theme, Logo, and Brand Colors

**Entry point:** App configuration, theme, frontend extensions/overrides.

**Not needed:** forking the design library or editing core components just to apply branding.

**Verification:** responsiveness across devices, dark/light mode (if enabled), accessibility, routes, and menus keep working; branding does not break plugin pages.

### Scenario B — Showing Per-Component CI/CD Status

**Entry point:** install a matching CI/CD plugin, use annotations to map to the source system, mount a card on the entity page, or write a frontend extension if none exists.

**Not needed:** injecting dynamic build numbers into the core entity model or altering the Catalog processing engine.

**Verification:** unauthorized users cannot view restricted data; handles missing pipelines, API errors/timeouts, and stale data; back-links to CI/CD are accurate.

### Scenario C — Scaffolding Standard Services with Namespace and Pipeline

**Entry point:** edit Software Templates, skeletons, and built-in actions; if a custom provisioning command is needed, add a Scaffolder backend module calling a platform API.

**Not needed:** modifying the Scaffolder task engine.

**Verification:** valid parameters, validation rules, API authorization, task logs, safe retries, and rollback/cleanup if repository creation succeeds while namespace provisioning fails.

### Scenario D — Syncing Groups/Owners from an HR/IAM System

**Entry point:** appropriate auth integration, identity resolver, Catalog provider/processor, or integration module; explicitly document user-to-group mappings and data sources.

**Not needed:** patching the Group model or bypassing the permission framework.

**Verification:** sign-in, group membership changes, permission revocation, disabled accounts, owner mappings, consistency, and sync lag. `spec.owner` metadata never grants permissions by itself.

### Scenario E — Enforcing Production Deployment Approval Policies

**Entry point:** integrate the permission framework and organizational policies; a dedicated approval backend plugin or service; enforce authorization in the executing CD API.

**Not needed:** editing the Deploy button in core and treating a hidden button as a security control.

**Verification:** both direct API calls and UI enforce permissions; unauthorized users are rejected by the backend and target system; audit trails record the approver and deployed version.

### Scenario F — Searching Internal Technical Documentation

**Entry point:** configure Search, add collators/indexers via supported APIs; use TechDocs, providers, or result-rendering plugins.

**Not needed:** forking the Search plugin just to change search sources or result rendering if extensions exist.

**Verification:** results respect access permissions, update with source changes, never leak private docs, and stay searchable when indexing is slow or temporarily failing.

## 10. When No Suitable Extension Point Exists

A requirement may genuinely lack a public extension mechanism. Even then, evaluate options in order:

1. **Clarify what is missing:** look for APIs, hooks, configs, or equivalent plugins/modules in the current version. A limitation in an older release may already be solved in a newer one.
2. **Wrap behavior in a plugin or adapter:** implement custom functionality talking to stable APIs rather than importing internal paths like `@backstage/.../src/internal/...`.
3. **Propose or contribute an extension point upstream:** describe the general need, API contract, ownership, and backward compatibility so the community benefits.
4. **Use a time-boxed patch/fork when truly necessary:** document scope, base upstream commit, rationale, owner, regression tests, security fix sync plan, and exit criteria from the fork.

Sometimes core edits are warranted to fix a platform bug or develop an upstream contribution. That is deliberate framework maintenance, distinct from silently patching dependencies solely for portal personalization. Avoid treating forks as the default answer for a single team's request.

### The Hidden Cost of Forking

Suppose an organization copies the Catalog plugin just to add one custom card. On every Backstage upgrade, the platform team must re-evaluate dependencies, security patches, API changes, frontend/backend compatibility, and new community features. If the card can be provided via an app extension, the platform team only maintains that card. The difference is the **surface area of code you are accountable for**.

Also avoid "invisible forks": `patch-package`, post-install scripts mutating `node_modules`, overriding private exports, or runtime monkey patching. These still bind your product to implementations with no stability contract.

## 11. Quality Control and Upgrade Lifecycle

Picking the right mechanism is only step one; a good customization must remain operable across multiple Backstage releases.

### 11.1. Acceptance Criteria

| Check group | Concrete questions |
| --- | --- |
| Scope | Does it touch core, private APIs, or third-party package internals? |
| Correctness | Does it handle normal cases, empty data, and API failures? |
| Permissions | Are permissions enforced in the backend/target API rather than only hiding UI? |
| Data | Are source of truth and stale data handling defined? |
| Compatibility | Does it use public APIs matching the active frontend/backend versions? |
| Testing | Are unit tests for custom logic, integration tests for seams, and portal/workflow smoke tests in place? |
| Operations | Are logs, request/task IDs, metrics, timeouts, retries, and runbooks in place? |
| Upgrades | Are package owners, changelogs, and rollback playbooks defined? |

### 11.2. Controlled Upgrade Process

When upgrading Backstage versions:

1. Review release notes and API changes for installed packages, especially the frontend system, backend modules, service factories, and Scaffolder.
2. Bump related packages following official guidance; avoid mismatched version pins across packages that can trigger type or runtime errors.
3. Build/typecheck, run tests for customizations, boot the app with representative config, and verify route/plugin loading and backend APIs.
4. Run smoke tests for critical journeys: sign-in, Catalog lookup, TechDocs reading, running templates, checking CI/CD, and verifying permissions.
5. Inspect logs and deprecation warnings; replace legacy mechanisms once supported new APIs stabilize.
6. Monitor post-deployment and keep a rollback plan ready in case a plugin or business action is impacted.

For legacy frontends, an upgrade step may include planning a move to the new frontend system. That migration **must be managed as an architectural change**, never mixing two configuration styles without verifying compatibility.

## 12. Recording an Architecture Decision (ADR) for a Customization

A short record helps reviewers understand the choice. Example:

~~~md
# ADR: Display CI Status on the Component Page

## Context
Teams need to see the latest build and log link per Component.

## Decision
Reuse the existing CI plugin and annotations for repository mapping.
Mount the card onto the Component page using an app-compatible extension.

## Rationale
CI is the source of truth; Catalog only holds linking metadata.
The solution avoids modifying the Catalog schema or core code.

## Risks
CI tokens, view permissions, API rate limits, stale cached data.

## Verification
Missing annotation -> clear status message.
API returns 403/timeout -> never leaks tokens, displays error path.
Backstage upgrade -> verify card and related routes.

## Revisit Conditions
Current plugin becomes incompatible or upstream introduces a better standard extension.
~~~

An ADR does not need to be long, just thorough enough for other teams to understand **where edits live, why the choice was made, and how to verify it stays valid**.

## 13. Practice Exercise: Designing Customization Scope

A team wants to deliver six requirements for the Backstage portal:

1. Rename the portal to "Developer Hub."
2. Add a runbook link for each service.
3. Display "Last deployment" next to Component details.
4. Create a Scaffolder step calling an internal API to provision a database.
5. Automatically import Teams/Groups from the HR system.
6. Enforce an entity naming rule allowing a new character set that violates current Catalog model assumptions.

Classify each requirement by **minimum scope**, specifying execution location and risks. Reference guide:

| Requirement | First choice | Key considerations |
| --- | --- | --- |
| 1 | `app-config.yaml` with supported config keys | Verify the rendered title on the frontend |
| 2 | TechDocs, metadata links, or existing annotations | Document conventions and runbook ownership |
| 3 | CD/CI plugin, card, or frontend extension | CD system owns state; requires permissions and stale handling |
| 4 | Software Template + backend module adding a custom action | Restrict DB provisioning privileges, idempotency, audit, and cleanup |
| 5 | Identity/Catalog provider or integration module | Identity mapping, owners, latency, access permissions |
| 6 | Re-evaluate requirement, avoid altering core model; normalize input names instead | Broad compatibility risk; only evaluate core model extension after understanding impact |

For requirement 6, ask: do special characters really belong in `metadata.name`, or can the identifier stay compliant while placing the display name in `metadata.title`? Using appropriate metadata usually minimizes risk compared to changing core validators.

## 14. Pitfalls to Watch Out For

**"Editing `App.tsx` is always right."** In the new frontend, extensions and configuration are typically standard; in legacy apps, `App.tsx` may wire routes. Always verify which architecture is running and the scope of each change.

**"Writing a custom plugin is always safer."** Custom plugins still carry dependency, auth, API, and operational burdens. Standard plugins or modules that meet requirements usually save maintenance effort.

**"If a backend module can do it, it can call any API without checking permissions."** Backend modules are only technical extension points. Domain authorization must still be enforced properly at the backend/target API with auditing.

**"Adding fields to Catalog is the best way to store every status."** Catalog metadata and runtime state differ in churn rate, source of truth, and lifecycle. Store only appropriate metadata and let plugins query live runtime data.

**"Patching inside `node_modules` isn't a fork."** From an upgrade accountability standpoint, it is still modifying dependency code outside the contract.

**"Every API from online examples works."** Backstage evolves across versions. Some examples use the legacy backend or `/alpha` imports that have moved to stable exports; always match documentation to your version and read release notes.

## 15. Architectural Summary

Backstage is designed to be **customized by composing and extending the application**. Most developer portal requirements can be solved through configuration, Catalog metadata, Software Templates, TechDocs, frontend extensions, backend modules, or organization-owned plugins. These layers satisfy the goals of DEVOPS_BACKSTAGE: delivering self-service experiences, integrating DevOps tools, managing identity, and deploying the portal securely.

When choosing scope, ask: **does this change data, UI, workflow, backend behavior, or the framework?** Answering accurately keeps code in clearly owned places, enforces permissions at proper boundaries, reads live truth from source systems, and minimizes effort on every Backstage upgrade.

## References

1. [Backstage — Architecture overview](https://backstage.io/docs/overview/architecture-overview/) — distinguishing Core, App, Plugins, and frontend/backend blocks.
2. [Backstage — Building Frontend Apps](https://backstage.io/docs/frontend-system/building-apps/) — wiring features, routes, configuration, and frontend extensions.
3. [Backstage — Frontend Extension Overrides](https://backstage.io/docs/frontend-system/architecture/extension-overrides/) — overriding via public APIs.
4. [Backstage — Backend System](https://backstage.io/docs/backend-system/) — backend plugins, modules, and core services.
5. [Backstage — Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/) — designing and using extension points.
6. [Backstage — Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/) — module constraints and initialization order.
7. [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/) — authoring actions for Scaffolder.
8. [Backstage — Extending the Catalog Model](https://backstage.io/docs/features/software-catalog/extending-the-model/) — when to extend the Catalog and associated risks.
9. [Backstage — Static Configuration](https://backstage.io/docs/conf/) — application configuration and environment separation.
10. [Backstage — Release v1.44.0](https://backstage.io/docs/releases/v1.44.0/) — real-world example of Scaffolder extension point export changes.
