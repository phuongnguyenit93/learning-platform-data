# Exploring Packages, Plugins, and Workspace Structure in Backstage

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a Backstage project is commonly organized as a **monorepo** with multiple **Yarn workspaces**.
2. Distinguish between **workspace**, **package**, **frontend app**, **backend app**, **plugin**, and **plugin module**.
3. Read the directory structure from the project root down to plugin source code, identifying the roles of `package.json`, `app-config.yaml`, `catalog-info.yaml`, and entry points.
4. Trace the path from **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** to the backend and related DevOps tools.
5. Identify the appropriate locations for installing packages, developing internal plugins, sharing types, and managing dependencies.
6. Perform a **read-only exploration** and produce a foundational architecture map for a Backstage project before modifying source code.

> **DEVOPS_BACKSTAGE Module Context:** The goal of this module is to build a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience, while practicing plugin development, DevOps integrations, identity management, and secure portal deployment. This lesson focuses on how to **read and understand the codebase structure** as a foundation for those tasks.

## 1. Distinguishing Five Easily Confused Concepts

Backstage is a **plugin-extensible platform**. An organizational Backstage deployment typically places multiple JavaScript/TypeScript packages in a single repository to share a unified build system, versioning, and development workflow.

| Concept | Essence | Example | Key Takeaway |
| --- | --- | --- | --- |
| **Monorepo** | A single repository containing multiple related projects or packages | Repository `developer-portal` | This is a source code organization pattern; it does not dictate how many services are deployed |
| **Workspace** | A package recognized by the package manager in the workspaces configuration | `packages/app`, `packages/backend`, `plugins/release-insights` | A workspace has its own `package.json` and can depend on other workspaces |
| **Package** | A unit of source code/dependency with a name, version, scripts, and exports | `@backstage/plugin-catalog` or `@internal/plugin-release-insights` | Can be an internal package or published to a registry |
| **App/backend** | Entry packages used to run the portal | `packages/app`, `packages/backend` | Usually two separate entry points with distinct runtime roles |
| **Plugin/module** | Functional unit extending a frontend/backend system | Catalog frontend plugin, Catalog backend plugin, SCM module | A single business feature may span multiple packages |

**Do not equate a plugin with a UI folder.** A plugin can be a package running on the frontend, backend, an integration module, or a shared library. Similarly, a workspace is not necessarily a standalone application deployed to production.

In Backstage, the **frontend** renders pages, cards, and user interactions; the **backend** executes server-side operations such as Catalog synchronization, API interactions, scaffolding task management, and integrations requiring server credentials. Both may reside in the same monorepo while running as separate processes or functions.

## 2. High-Level Overview of a Backstage Project

When initializing a project with the official tool, you typically see a compact skeleton:

```text
developer-portal/
├── app-config.yaml
├── catalog-info.yaml
├── package.json
├── yarn.lock
└── packages/
    ├── app/
    │   ├── package.json
    │   └── src/
    └── backend/
        ├── package.json
        └── src/
```

**This is an illustrative structure**, not a fixed file list for every version. As the project grows, additional files may appear such as `app-config.local.yaml`, `app-config.production.yaml`, `.yarnrc.yml`, `tsconfig.json`, `plugins/`, `examples/`, `docs/`, a Dockerfile, CI configuration, or custom folders. Some files only appear when developers explicitly add them.

An expanded structure with internal plugins may look like this:

```text
developer-portal/
├── app-config.yaml                 # Shared Backstage configuration
├── app-config.production.yaml      # Environment-specific configuration, if any
├── catalog-info.yaml               # Entity descriptor, if provided by the project
├── package.json                    # Scripts and workspaces list
├── yarn.lock                       # Dependency version lockfile
├── .yarnrc.yml                     # Yarn configuration, if used
├── packages/
│   ├── app/                        # Frontend app
│   │   ├── package.json
│   │   └── src/
│   │       ├── App.tsx             # Frontend assembly point in many app templates
│   │       └── index.tsx           # Entry point in some templates
│   └── backend/                    # Backend app
│       ├── package.json
│       └── src/
│           └── index.ts           # Backend feature registration entry point
└── plugins/                         # Custom-developed plugins, if any
    ├── release-insights/            # Example frontend plugin
    │   ├── package.json
    │   ├── dev/
    │   └── src/
    ├── release-insights-backend/    # Example backend plugin
    │   ├── package.json
    │   └── src/
    └── release-insights-common/     # Shared data types, if needed
        ├── package.json
        └── src/
```

Do not try to edit every folder right after creating the app. Exploration aims to answer **where the source code lives**, **who consumes that package**, **which runtime it executes in**, and **where registration is configured**.

### 2.1. Focus on Boundaries, Not Just Folder Names

```mermaid
flowchart TB
    DEV[Developer in Browser] --> APP[packages/app<br/>Backstage Frontend]
    APP -->|HTTP API with proper auth| BACK[packages/backend<br/>Backstage Backend]
    APP --> FP[Frontend plugins<br/>Pages, cards, extensions]
    BACK --> BP[Backend plugins and modules]
    BP --> GIT[Git / SCM]
    BP --> CI[CI/CD and DevOps tools]
    BP --> DOCS[Catalog, TechDocs, and data services]
    IDP[Identity Provider / SSO] -.-> APP
    IDP -.-> BACK
    COMMON[Shared types / common package] -.-> FP
    COMMON -.-> BP
```

Arrows show conceptual interaction directions. Specific SSO, login, and permission checks depend on the project's authentication mechanism. Frontend plugins must never store server tokens or directly access secret resources simply because backend and frontend packages share the same repository.

## 3. Exploring Files in the Root Directory

### 3.1. Root `package.json`: Defining Workspaces and Shared Scripts

An **illustrative** configuration example (not an exact replica of every Backstage project):

```json
{
  "name": "developer-portal",
  "private": true,
  "workspaces": [
    "packages/*",
    "plugins/*"
  ],
  "scripts": {
    "start": "backstage-cli repo start"
  }
}
```

Inspect three key entries:

- `private`: application repositories are typically managed internally and are not intended to publish the root package to a registry.
- `workspaces`: path patterns where Yarn discovers packages; globs must match actual directories.
- `scripts`: shared commands such as `start`, `build`, `lint`, `test`, or TypeScript checking. **The exact list and implementation are decided by the project.**

Do not add a frontend plugin's dependency into root `dependencies` merely because Yarn commands are run from the root. Whichever package uses a dependency should normally declare that dependency itself.

### 3.2. `yarn.lock` and Package Manager Configuration

`yarn.lock` records resolved dependency versions, supporting reproducible installs between team machines and CI. Files like `.yarnrc.yml` indicate Yarn configuration (if present), though Yarn versions and package linking modes may differ across projects.

During exploration, record:

- Node.js and Yarn versions required by the project via `engines`, config, or version-appropriate official documentation.
- `packageManager` if present in `package.json`.
- Workspace configuration and how the resolver links local packages.
- Build/test scripts provided by the project; do not assume a command exists without checking.

### 3.3. `app-config.yaml` and Environment-Specific Config Files

`app-config.yaml` describes Backstage's runtime configuration. Examples of configuration groups commonly identified:

| Configuration Group | Purpose During Exploration |
| --- | --- |
| `app` | Frontend address, UI branding, and frontend feature settings |
| `backend` | API address, service connections, and backend settings |
| `auth` | Sign-in mechanisms, identity providers, and related settings |
| `catalog` | Entity declaration/ingestion sources and Catalog rules |
| `integrations` | Connection points to GitHub, GitLab, or other SCM sources if used by the project |
| `techdocs` | Documentation build/storage/serving strategy matching the system |
| `permission` or custom plugin config | Authorization policies and integration points, if declared |

Sensitive values are passed through **environment variables and secret managers**. Never put real tokens, private keys, or passwords into examples, frontend code, or Git history. Configurations may differ between local and production; inspect the exact config chain loaded in each environment.

### 3.4. `catalog-info.yaml` Is Not `app-config.yaml`

These two files have similar names but serve completely different roles:

| File | Question It Answers | Example |
| --- | --- | --- |
| `app-config.yaml` | How does Backstage run and connect to systems? | `backend.baseUrl`, Catalog locations, SCM integrations |
| `catalog-info.yaml` | What is a software component or set of entities, and who owns it? | `Component`, `Group`, `System`, `spec.owner` |

Example of a service descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: Payment processing API
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: checkout
```

For `owner` and `system` references to resolve meaningfully, the Catalog needs the corresponding `Group` entity and `System` entity. The mere existence of a YAML file in a repository **does not guarantee** it has been ingested by the Catalog: proper entity registration/reading must be configured.

## 4. `packages/app`: Entry Point of the Portal Frontend

`packages/app` is the package running the UI application. Here you will find frontend assembly code, UI dependencies, and how plugins appear in the portal.

| Common Location | Role |
| --- | --- |
| `packages/app/package.json` | Declares frontend dependencies and app scripts |
| `packages/app/src/App.tsx` | Sets up or assembles the frontend application in many Backstage templates |
| `packages/app/src/index.tsx` or equivalent entry point | Bootstraps the React app per template |
| `packages/app/src/components/` | App-level UI components, if customized by the project |
| Layout/route/extension override files | Customizes navigation, Catalog pages, entity cards, visibility permissions |

### 4.1. New Frontend System vs. Legacy Apps

Backstage now has the **new frontend system**. In newer templates, app construction typically goes through `createApp` from `@backstage/frontend-defaults`; plugins can be automatically recognized via **feature discovery** when the app declares the dependency and appropriate configuration.

Example of manually assembling an app with a feature **already defined elsewhere**:

```tsx
// packages/app/src/App.tsx (minimal example for new frontend system)
import { createApp } from '@backstage/frontend-defaults';
import { internalPlugin } from './plugins';

const app = createApp({
  features: [internalPlugin],
});

export default app.createRoot();
```

The snippet above **only illustrates where assembly happens**; it assumes the `./plugins` module exports a valid `internalPlugin`. Newer apps using feature discovery may not need to list every plugin manually in the `features` array.

In **legacy frontend** codebases, you may see `createApp` from `@backstage/app-defaults`, `createPlugin` from `@backstage/core-plugin-api`, and manually wired routes and components. When inspecting an existing project, **identify the frontend system from actual imports** before deciding how to register plugins. Do not randomly mix new API examples with legacy configuration.

### 4.2. Frontend Boundaries

The frontend should handle navigation, entity presentation, user interaction, and authorized API calls. Business logic requiring secret keys, querying non-public internal systems, or performing privileged tasks should reside in an appropriate backend or plugin.

For example, a "Release Insights" page might display deployment history for `payment-api`. The UI only sends requests with user context; the backend handles connecting to the CI/CD system, checking permissions, and formatting the returned data.

## 5. `packages/backend`: Entry Point of Backend Features

`packages/backend` is the package that assembles the Backstage backend. Many templates use the **new backend system**, where the app calls `createBackend` and registers each plugin/module via `backend.add`.

Minimal structural example:

```ts
// packages/backend/src/index.ts (structural illustration)
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-techdocs-backend'));

backend.start();
```

This snippet illustrates how backend features are wired together. Packages must be properly installed in `packages/backend`, with runtime configuration satisfying each plugin's requirements and optional modules as needed. This example does not imply that SCM providers, identity, permissions, or production storage are already configured.

| Component | Primary Responsibility During Exploration |
| --- | --- |
| `createBackend` | Creates and starts the backend application |
| `backend.add(...)` | Registers a backend plugin or supporting module |
| Catalog backend | Registers, syncs, processes, and serves Catalog entities |
| Scaffolder backend | Executes Software Template tasks and permitted actions |
| TechDocs backend | Serves documentation according to the configured storage/build strategy |
| Auth backend and modules | Provides components for authentication per chosen providers |
| Permission backend/policy | Participates in enforcing authorization policies at applicable integration points |

In older projects, you may encounter manual backend plugin setup directories, such as `packages/backend/src/plugins/` or entry points containing `createRouter` calls. This indicates legacy architecture or a transitional phase. **Do not assume every backend uses a single uniform layout.**

### 5.1. Backend Plugin vs. Backend Module

- **Backend plugin** provides an independent group of capabilities, such as Catalog.
- **Backend module** extends an existing backend plugin—for example, adding a processor, provider, SCM integration, or action matching the plugin's extension API.
- **Backend app** assembles the selected plugins/modules and runs them.

Plugins/modules are **code packages**, whereas a single backend app can load multiple plugins/modules inside the same deployed process. Separating repository packages does not force splitting them into independent microservices.

## 6. `plugins/`: Internal Extensions

The `plugins/` directory usually contains packages developed or customized by the organization. A brand-new app might not have internal plugins yet, since common plugins are installed from the registry directly into `packages/app` or `packages/backend`.

Backstage recommends splitting packages by runtime and reusability. For a hypothetical `release-insights` plugin, the following might appear:

| Package | Role | Consumed By |
| --- | --- | --- |
| `plugins/release-insights` | Frontend plugin, pages, and extensions | `packages/app` |
| `plugins/release-insights-backend` | Server API/logic serving release history | `packages/backend` |
| `plugins/release-insights-backend-module-foo` | Optional integration module for a backend plugin | Backend app or corresponding backend plugin |
| `plugins/release-insights-react` | Reusable components/hooks shared across frontend plugins | Frontend packages |
| `plugins/release-insights-node` | Shared APIs and utilities on the backend | Backend packages |
| `plugins/release-insights-common` | Data types/logic usable across runtimes | Frontend and backend if compatible |

Having all six package types is not mandatory. Split packages only when justified by runtime boundaries, reusable public libraries, or independent extension features.

### 6.1. Structure of a Frontend Plugin

Reference layout example:

```text
plugins/release-insights/
├── package.json
├── dev/
│   └── index.ts                 # Standalone plugin dev app, if present
└── src/
    ├── index.ts                 # Public exports
    ├── plugin.ts                # Frontend plugin declaration
    ├── components/              # UI, cards, pages
    └── ...                      # Hooks, extensions, tests as needed
```

In the **new frontend system**, look for `createFrontendPlugin` from `@backstage/frontend-plugin-api` and the extensions the plugin provides. In the **legacy frontend system**, look for `createPlugin` from `@backstage/core-plugin-api` and corresponding `createRoutableExtension`/route references. Identify the difference before referencing code samples.

### 6.2. Structure of a Backend Plugin

```text
plugins/release-insights-backend/
├── package.json
├── dev/                         # Isolated dev sandbox, if present
└── src/
    ├── index.ts                 # Backend feature export
    ├── plugin.ts                # createBackendPlugin and component registration
    ├── router.ts                # HTTP routes, if the plugin needs them
    └── services/                # API access and business logic
```

In the new backend system, logic is typically organized around `createBackendPlugin` from `@backstage/backend-plugin-api`, combined with core services and appropriate extension points. Code managing DevOps tokens or internal API access should live here or in an appropriate integration/backend module.

### 6.3. Distinguishing Frontend and Backend Plugins with Similar Names

A Catalog capability may consist of **multiple packages**: frontend to display entities, backend to provide data, modules to add ingestion methods, and type libraries for other packages. Therefore:

- Installing a **frontend plugin** does not automatically make the backend API present.
- Installing a **backend plugin** does not automatically create UI pages.
- A backend module depends on an extension point and host plugin; merely adding a package to the repository does not mean the module is registered.
- Each package must be properly listed in workspaces, dependencies, and the corresponding plugin system.

## 7. Understanding Dependency Relationships Between Packages

A monorepo can contain dozens of workspaces. To understand the structure, **read each package's `package.json`**, not just folder names.

Example of an internal frontend plugin with **hypothetical** package metadata:

```json
{
  "name": "@internal/plugin-release-insights",
  "version": "0.1.0",
  "private": true,
  "main": "src/index.ts",
  "dependencies": {}
}
```

The `dependencies` section is left empty to avoid suggesting an incompatible version; an actual frontend package must declare the dependencies it uses, such as `@backstage/frontend-plugin-api`, at versions managed by the repository/Backstage CLI. Also follow the actual `exports`/`main`/`types` generated by the scaffold generator.

Fields to inspect:

| Field | Exploration Question |
| --- | --- |
| `name` | What is the Yarn package name used to identify this workspace? |
| `private` | Is the package internal-only or intended for publishing? |
| `dependencies` | Which packages does this package need at runtime? |
| `devDependencies` | What tools are used for development, type checking, and testing? |
| `peerDependencies` | Which dependencies does the package expect consumers to provide? |
| `scripts` | How can checks/builds/starts be run for this package alone? |
| `main` / `types` / `exports` | Where are the public entry points? |
| `backstage.role` if present | How does Backstage CLI recognize this package's role? |

Even when two workspaces share the same repository, a dependency must still be **explicitly declared** if one package imports another. Do not rely on `node_modules` accidentally containing a transitive dependency.

### 7.1. Dependency Boundaries

A useful rule of thumb:

```mermaid
flowchart TB
    APP[packages/app] --> FRONT[frontend plugin]
    BACK[packages/backend] --> BPLUGIN[backend plugin]
    FRONT --> REACT[plugin-react if present]
    FRONT --> COMMON[plugin-common if present]
    BPLUGIN --> NODE[plugin-node if present]
    BPLUGIN --> COMMON
    REACT --> COMMON
    NODE --> COMMON
```

Do not import Node.js backend code (such as database drivers, secret managers, or `fs`) directly into a frontend plugin. `-common` libraries should only hold runtime-compatible models and logic genuinely shared across sides. When frontend and backend need to exchange data, design explicit API contracts and authorization checks.

### 7.2. Three Common Linking Patterns

1. **Registry package:** `@backstage/plugin-catalog` is listed in the app's `dependencies`.
2. **Local workspace package:** `@internal/plugin-release-insights` is developed in `plugins/release-insights`, and the app depends on it.
3. **Runtime API integration:** the frontend sends HTTP requests to the backend; the backend calls DevOps systems. This is a runtime interaction, not `packages/app` directly importing code from `packages/backend`.

Distinguishing these three patterns helps trace issues like "plugin exists but does not show up in the portal", "API returns 404", or "build fails because the wrong package was imported".

## 8. Tracing an End-to-End Journey Across Workspaces

Suppose a user wants to create a new service, view its owner, read documentation, and locate its pipeline. You can trace across the following components:

```mermaid
sequenceDiagram
    actor U as Developer
    participant A as Frontend app
    participant S as Scaffolder backend
    participant G as Git/SCM
    participant C as Catalog backend
    participant T as TechDocs
    participant CI as CI/CD

    U->>A: Select Software Template
    A->>S: Submit service creation task (authenticated)
    S->>S: Validate permissions/inputs per config
    S->>G: Create repository and metadata
    S-->>A: Task status
    G-->>C: Metadata ingested per configured mechanism
    U->>A: Search Component and owner
    A->>C: Query entity
    C-->>A: Component/Group details
    U->>A: Open TechDocs
    A->>T: Request documentation
    T-->>A: Permitted content
    U->>A: View pipeline
    A->>CI: Access via authorized plugin/API
```

This diagram is a **conceptual journey**: the actual path to CI/CD may go through a backend integration/plugin rather than direct access; TechDocs may use dedicated storage and publishers. The goal is to pinpoint responsibility boundaries, not assume all tasks are supported out of the box.

| User Need | Where to Start Exploring | Verification Questions |
| --- | --- | --- |
| Find `payment-api` in the catalog | Catalog frontend, Catalog backend, entity sources | Where is the entity ingested from? Does it have a valid owner? |
| View owning team members | Catalog `Group`, identity/SSO integration | Does `spec.owner` point to a maintained group? |
| Run a template to create a service | Scaffolder frontend/backend, template descriptor | Who has permission to run it? Which action creates the repository? |
| Read TechDocs | TechDocs frontend/backend, docs in repository | How are docs built and published? |
| View CI/CD | UI plugin, backend integration/proxy, or source API | Are tokens, read permissions, and service–pipeline links properly configured? |
| Extend an internal plugin | `plugins/<plugin-name>` and consumer packages | Which frontend/backend package needs the dependency added? |

## 9. A 20–30 Minute Project Exploration Workflow

The steps below are primarily **read-only and observational**. Run them from the **root directory of the Backstage project under inspection**, meaning the directory containing the root `package.json`. Do not confuse it with the `DEVOPS_BACKSTAGE` learning module directory.

### Step 1 — Identify the Package Manager Tooling

```bash
node --version
yarn --version
```

Compare Node.js/Yarn versions against the requirements of the Backstage version you are using. If Yarn is missing or Node is unsupported, record the environment status before attempting installation commands.

### Step 2 — Identify Root and Workspaces

Open the root `package.json` to inspect `workspaces`, `packageManager`, and `scripts`. In Yarn environments supporting the corresponding syntax, you can run:

```bash
yarn workspaces list
```

**Note:** Commands to list workspaces differ between older and newer Yarn versions; if a command is unrecognized, read the `workspaces` configuration directly and consult `yarn --help`/`yarn workspaces --help` for your installed version. Do not change the Yarn version just to use a command syntax from an example.

In some projects, the workspace list may include `packages/*`, `plugins/*`, and other internal tooling packages. Do not assume workspace names match folder names; check the `name` field.

### Step 3 — Trace Frontend/Backend Entry Points

Look inside these files:

- `packages/app/package.json`: frontend dependencies; `start` script.
- `packages/app/src/App.tsx` or equivalent entry point: `createApp`, feature discovery, plugin imports, layout/routes.
- `packages/backend/package.json`: backend plugins, modules, scripts.
- `packages/backend/src/index.ts` or equivalent entry point: `createBackend`, `backend.add`, `backend.start`.

If `rg` (ripgrep) is available, example exploration commands include:

```bash
rg -n "createApp|createFrontendPlugin|createPlugin" packages/app plugins
rg -n "createBackend|backend.add|createBackendPlugin" packages/backend plugins
rg -n "plugin-catalog|plugin-techdocs|plugin-scaffolder" packages plugins
```

`rg` will report an error if the `plugins` directory does not exist yet; that does not mean the Backstage project has no plugins, as many plugins come from the registry. If `rg` is unavailable, use your IDE's **Find in Files** or an available file search tool.

### Step 4 — Build a Table of Packages and Consumers

For each significant package, record:

| Package | Role | Runtime | Consumed By | Data Source / Task |
| --- | --- | --- | --- | --- |
| `packages/app` | UI App | Browser | Portal users | Catalog, TechDocs, plugin pages |
| `packages/backend` | Backend app | Node.js | UI App and authorized integrations | Backend APIs/logic |
| `plugins/release-insights` (hypothetical) | UI plugin | Browser | UI App | Displays release status |
| `plugins/release-insights-backend` (hypothetical) | Backend plugin | Node.js | Backend app | Calls CI/CD APIs with server credentials |

This table is a **dependency map**, not a checklist of mandatory directories.

### Step 5 — Check Configuration and Input Data

Read configuration files to locate frontend/backend URLs, entity sources, SCM integrations, auth, and TechDocs. Find a real Component in the Catalog, trace its owner to a Group, and follow its URL back to the repository. For each piece of data, ask: "Where is it updated from, who owns it, and on what cadence?"

Do not copy secrets from environment files or logs into exploration notes. If illustration is needed, use variable names instead of real values, such as `GITHUB_TOKEN`.

### Step 6 — Observe the Running App (Only When the Environment Is Ready)

A common command at the root of an installed app:

```bash
yarn start
```

In the official scaffold, this command can run both frontend and backend concurrently. Watch the logs to identify starting packages, loaded plugins/backend modules, UI/API addresses, and configuration errors. In typical development environments, the UI may be at `http://localhost:3000`, but trust the actual logs and `app.baseUrl` configuration.

**You do not need to create another Backstage app just for this exploration exercise** if you already have a workspace to study. Starting from the active project yields conclusions aligned with its actual version and customizations.

## 10. Adding Plugins in the Right Place and Role

Suppose the team wants to add a page showing deployment stability. Determine the architecture before installing packages:

1. Does the page only link to an existing CI/CD URL, or does it require aggregated data?
2. Can the CI/CD API be safely called from the frontend? If a server token is needed, place connection logic in a backend plugin or properly configured proxy.
3. Which `Component` and which users are the data and permissions tied to?
4. Does the capability already exist in a registry plugin, or is an internal plugin needed?
5. Will extensions be reused across other plugins, warranting `-common`/`-react`/`-node` packages?

### 10.1. Example: Installing a Frontend Plugin from the Registry

Following the per-package model, a frontend plugin is normally added to `packages/app`:

```bash
# Example of a real package in the Backstage ecosystem
yarn --cwd packages/app add @backstage/plugin-catalog
```

This command **modifies dependencies**, so only run it when actually installing a plugin. In the new frontend system with feature discovery, declaring the dependency may suffice for plugin discovery; in legacy systems or custom integrations, additional import/route/extension steps per plugin docs are required. If the package is already installed, do not run this again.

### 10.2. Example: Adding a Backend Plugin

A backend plugin must be declared in the backend package, then registered/configured according to the backend system in use:

```bash
# Example dependency install command; do not run during a read-only exploration
yarn --cwd packages/backend add @backstage/plugin-catalog-backend
```

In the new backend system, the entry point may use `backend.add(import('@backstage/plugin-catalog-backend'))`. Additional modules must be selected and registered separately. Data access permissions do not automatically appear simply by installing a package.

### 10.3. Example: Generating an Internal Plugin

Backstage's generator tool typically provides:

```bash
# Run at the root of the Backstage app when you genuinely want to create a package
yarn new
```

Then select the appropriate template, such as `frontend-plugin` or `backend-plugin`. The generator creates the package, scaffolds sample code, and may update dependencies or build config depending on the version. Therefore, **do not run the generator when your goal is strictly structural inventory**.

The install and generator commands in this section show **where changes belong**; they are not actions executed in this lesson.

## 11. Identifying Architecture Errors from Workspace Structure

| Symptom | First Place to Check | Reasoning |
| --- | --- | --- |
| Plugin exists in `plugins/` but does not appear on the portal | `packages/app/package.json`, feature discovery/routes | Is the package consumed by the app and are extensions wired up? |
| Plugin backend API returns 404 | `packages/backend`, `backend.add`, route registration | Is the plugin installed and registered, and is the endpoint path correct? |
| Importing an internal package reports not found | `name`, `workspaces`, `dependencies`, exports, and lockfile | Is the package inside workspaces and properly declared as a dependency? |
| Frontend code asks for Node built-ins | Import paths from app/frontend plugin | Did it accidentally import a `-backend` package or server-only utility? |
| Catalog does not show a service | Entity descriptor, `catalog` config, ingestion logs | Was the YAML registered/ingested, and is it valid? |
| `spec.owner` is set but Group link is broken | Component/Group descriptors and entity ref | Does the Group exist and does the entity ref match namespace/kind/name? |
| Template creates a repository but service does not appear | Scaffolder task, output metadata, Catalog registration | Did the creation flow configure registration or discovery? |
| TechDocs fails to open or is empty | Docs repository, builder/publisher, `techdocs` config | Are the docs source and build/publish pipeline aligned? |
| Sign-in succeeds but an action is denied | Identity mapping, permission policy, backend and target system rights | Successful authentication does not equal authorization for every action |

When diagnosing, follow the chain **package → dependency → feature registration → configuration → data/permissions → runtime**. This separates source layout issues from integration or metadata quality problems.

## 12. Principles for Keeping Workspaces Maintainable

### 12.1. Place Code Close to Where It Executes

- UI pages, Catalog cards, and navigation belong in the frontend plugin/app.
- API integrations with secret keys, server logic, and scheduled tasks belong in backend plugins/modules.
- Models/types used across both runtimes belong in a `-common` library if needed.
- UI widgets reused across plugins belong in `-react` once reuse is clear.
- Environment configuration belongs in the project's managed config mechanism, not hardcoded inside React components.

### 12.2. Respect Dependency Boundaries

Keep packages focused with clear responsibilities and unidirectional dependencies matching their runtime. Avoid circular dependencies—for instance, a frontend plugin importing a backend plugin which in turn imports UI logic. Such links make builds unpredictable and expose APIs that should remain private.

### 12.3. Maintain Ownership for Both Packages and Data

An internal plugin needs maintainers, tests, changelogs, and an update process. Likewise, Catalog entities have owners; TechDocs files have maintainers; Software Templates have reviewers for actions and permissions. **Ownership of a plugin/package** and **ownership of a service in the Catalog** are related, yet distinct concepts.

### 12.4. Keep Version Updates Controlled

Backstage and its plugins evolve rapidly. When upgrading, review `@backstage/*` versions, Node/Yarn requirements, frontend/backend API changes, and migration guides. Avoid mixing legacy examples with the new frontend system without checking compatibility. Use the project's chosen update mechanism and verify with actual build/test runs.

## 13. Hands-On Lab: Mapping the DEVOPS_BACKSTAGE Workspace

**Context:** You have been handed a Backstage repository used as a developer portal. The organization wants to expand Catalog pages, bring TechDocs into the workflow, and add a plugin showing CI/CD status.

**Assignment:** Complete a structural map in roughly one page of documentation, following these steps:

1. Inspect the root `package.json` and `workspaces` paths. Record the actual package names of `packages/app` and `packages/backend`.
2. Locate frontend and backend entry points. Record evidence (filenames/imports) confirming which frontend system and backend system are in use.
3. Pick one existing frontend plugin and one existing backend plugin. Record package name, package type, entry point, dependencies, and where they are registered.
4. Locate the source of a Catalog entity and distinguish `catalog-info.yaml` from `app-config.yaml`. Trace `owner` to a `Group` if sufficient data exists.
5. Given the requirement to display deployment status, propose what belongs in the frontend, backend, and shared libraries. Specify where permissions are checked and tokens are protected.
6. Draft a table of packages to modify if the project integrates a new Software Template and TechDocs for that service.
7. List two things you **cannot conclude** from directory structure alone (such as whether a plugin runs cleanly or owner data is accurate), and what runtime/data evidence is needed next.

Note template:

```markdown
# Workspace map: Developer Portal

- Root package: ...
- Yarn/Node version: ...
- Workspaces: ...
- Frontend entry point: ...
- Backend entry point: ...
- Frontend system identified from imports: ...
- Backend system identified from imports: ...

| Package | Type | Runtime | Consumer | Registered At |
| --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... |

Catalog → TechDocs → Templates → CI/CD journey:
- Entity data: ...
- Owner and Group management source: ...
- Backend feature: ...
- Frontend plugin: ...
- Permissions/credentials: ...

Evidence-backed findings:
1. ...
2. ...

Unverified points:
1. ...
2. ...
```

**Self-Assessment Criteria:**

- Every conclusion cites an observed filename, import, `package.json` field, or log.
- Registry-published packages are not confused with local plugins in `plugins/`.
- Correctly identifies consumers of frontend/backend plugins and their runtime communication paths.
- Distinguishes `app-config.yaml` from Catalog entity descriptors.
- Does not propose storing credentials or enforcing server permissions inside frontend packages.
- Can explain which packages require edits when adding a new feature, and why.

## 14. Mental Map for Continued Learning

After this exploration, you should be able to answer four questions in order:

1. **What does the workspace contain?** — Root `package.json` describes packages, `packages/app` runs the frontend, `packages/backend` runs the backend, and `plugins/` holds internal plugins if present.
2. **Where do features live?** — A Catalog, TechDocs, or Scaffolder journey may span multiple frontend/backend plugins and separate configs.
3. **How do packages connect?** — Dependencies are declared via `package.json`; frontend/backend communication happens over runtime APIs rather than importing server code into the browser.
4. **Who manages data and permissions?** — Catalog has metadata sources and owners; TechDocs has content sources; Templates have tasks and permissions; backend integrations have credentials and operational policies.

With this map in hand, you have the foundation to implement the next parts of **DEVOPS_BACKSTAGE**: refining the Software Catalog, modeling ownership metadata, building Software Templates/TechDocs, developing DevOps integration plugins, configuring identity, checking permissions, and operating the portal safely.

## References

The following official documentation describes current architecture and workflows; cross-check against your project's exact Backstage version when applying:

- [Backstage — Standalone Installation](https://backstage.io/docs/getting-started/): app structure and the two main packages.
- [Backstage — Building Frontend Apps](https://backstage.io/docs/frontend-system/building-apps/): `createApp` and assembling the new frontend system.
- [Backstage — Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/): current frontend plugin structure.
- [Backstage — Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/): backend plugins and runtime roles.
- [Backstage — Build System](https://backstage.io/docs/tooling/cli/build-system/): tools for building, testing, and developing packages.
- [Backstage — Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/): installing frontend plugins and feature discovery.
- [Backstage — ADR011: Plugin Package Structure](https://backstage.io/docs/next/architecture-decisions/adrs-adr011/): conventions for organizing plugin packages.
