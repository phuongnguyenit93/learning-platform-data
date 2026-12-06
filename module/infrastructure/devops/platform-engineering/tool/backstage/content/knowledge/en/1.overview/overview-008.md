# Prerequisite Knowledge: Git, TypeScript, React, Node.js, and Operations

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Overview  
> **Objective:** Build the technical foundation for creating a developer portal with Backstage—combining the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience—and prepare to develop plugins, integrate DevOps systems, manage identity, and deploy the portal securely.

## 1. Why Is This Background Needed?

Backstage is a platform for building an **Internal Developer Portal (IDP)**. Developers use a single interface to discover services, see which team owns them, read documentation, scaffold projects from templates, and inspect operational tool data. Beneath that experience lie frontend, backend, source repositories, APIs, and deployment infrastructure.

Backstage uses **TypeScript** as its primary language, **React** for the UI, **Node.js** for backend services, and typically integrates with source control platforms like GitHub/GitLab. In production, the portal requires identity configuration, data connections, secrets management, observability, and deployment pipelines. Knowing individual syntax alone is not enough: learners must understand how these layers work together.

| Foundation | How It Is Used in Backstage | Practical Skills Needed |
| --- | --- | --- |
| Git and collaboration workflows | Managing portal source code, `catalog-info.yaml`, TechDocs content, and Software Template skeletons | Branches, commits, pull requests, reviews, conflict resolution, branch protection |
| TypeScript | Defining Catalog data contracts, props, APIs, backend plugins, and catching type errors | Types, unions, interfaces/types, generics, `async/await`, handling `unknown` |
| React | Rendering pages, info cards, filters, loading states, and frontend plugins | Components, props, hooks, state, effect lifecycles, accessibility |
| Node.js and package ecosystem | Running backend plugins, calling Git/CI/CD APIs, developing and building monorepos | Runtime, environment variables, HTTP, async I/O, Yarn, workspaces, logging |
| Operations and security | Running the portal reliably, authorizing access, administering PostgreSQL, and integrating DevOps | Linux/CLI, Docker, basic Kubernetes, DNS/TLS, secrets, SSO, CI/CD, observability |

**Expected proficiency:** Be able to read, modify, and test a small portal feature; diagnose a build/runtime error; and explain the dependencies required to promote that feature to a test environment.

## 2. Architectural Map to Keep in Mind

~~~mermaid
flowchart LR
  Dev["Developer"] --> UI["Backstage frontend<br/>React + TypeScript"]
  UI --> BE["Backstage backend<br/>Node.js + TypeScript"]
  BE --> DB[("PostgreSQL")]
  BE --> Git["Git provider<br/>Repositories + metadata"]
  BE --> Tools["CI/CD, Kubernetes,<br/>monitoring, cloud APIs"]
  BE --> Identity["SSO / identity provider"]
  Git --> Docs["TechDocs: Markdown<br/>and docs configuration"]
  Git --> Templates["Software Templates<br/>and project skeletons"]
~~~

The diagram shows typical connections without requiring every feature to share one network path:

- **Frontend** renders Catalog pages, project creation forms, docs content, and plugin UIs. It interacts with APIs and manages user state.
- **Backend** handles business logic, plugin/module registration, data source connections, and operations needing secrets—such as using a server token to query a Git provider.
- **Software Catalog** models entities like `Component`, `API`, `Resource`, `System`, `Domain`, `Group`, and `User`. Metadata captures objects and ownership relations, yet **ownership metadata does not automatically grant access permissions**.
- **Software Templates** execute resource/project creation workflows from templates through configured steps and actions. Control who may execute actions and what credentials actions use.
- **TechDocs** follows the *docs as code* model: documentation can live alongside repositories and be built/served via the docs system.
- **Operations** ensure the backend, data, identity, ingress, secrets, and integrations run securely, observably, and recoverably.

A frontend plugin is typically a TypeScript/React package; a backend plugin is typically a TypeScript package running on Node.js. How extensions, plugins, and modules register depends on the Backstage version and frontend/backend system used by the project, so consult APIs and examples matching the version pinned in the repository.

## 3. Git: Foundation for Traceable Changes

### 3.1. Understanding the Flow from Working Tree to Pull Request

Distinguish these states:

1. **Working tree:** File edits currently in your local workspace.
2. **Staging area (index):** Selected changes queued for the next commit.
3. **Commit:** A recorded snapshot with a message, history, and author.
4. **Branch:** An isolated line of development, usually short-lived for one task.
5. **Remote:** Repository hosted on GitHub, GitLab, or an equivalent Git platform.
6. **Pull/Merge request:** Where code checks, CI, and approvals happen before merging.

Suggested workflow example when adding an owner to a Catalog service (commands are for practicing in a learner sample repository):

~~~bash
git status
git switch -c docs/catalog-owner
git diff
git add catalog-info.yaml
git diff --cached
git commit -m "docs: declare catalog owner"
git push -u origin docs/catalog-owner
~~~

After pushing the branch, open a pull request on the Git provider explaining why ownership changed, how it was verified, and who should review. In practice, push only after confirming the staged files match your intended scope.

Essential diagnostic commands:

~~~bash
git status
git log --oneline --graph --decorate -10
git diff --check
git diff --name-only
git branch -vv
git fetch origin
~~~

`git fetch` updates remote tracking state without automatically merging into your current branch. When encountering a merge conflict, read both conflict blocks, understand the intent of each change, craft the right final result, and verify before committing. Avoid history-rewriting operations or discarding edits before knowing what data must be preserved.

### 3.2. How Does Git Relate to Catalog and TechDocs?

Example entity descriptor stored in a repository:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing API
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

Here:

- `kind: Component` describes a software component.
- `metadata.name` is the technical identifier recognizing the component in the Catalog.
- `spec.type` and `spec.lifecycle` describe its type and operational stage; real values should follow organizational conventions.
- `spec.owner` references a group entity; `group:default/payments` must exist or be synced into the Catalog for the relation to resolve meaningfully.
- `backstage.io/techdocs-ref` specifies the TechDocs source; setting this annotation alone does not mean docs have built successfully.

Metadata files are managed like code: updated via PRs, reviewed, and ingested into the Catalog as configured. Likewise, when editing Markdown guides or template skeletons, Git tracks history and CI validates changes before release.

**Practice task:** Create a branch, add a valid metadata file in a sample repository, explain the role of owner, compare before/after with `git diff`, and complete a PR with test notes.

## 4. TypeScript: Data Models and Component Contracts

### 4.1. Language Concepts to Master

TypeScript extends JavaScript with a static type system. Learners should be comfortable with `const`/`let`, objects, arrays, destructuring, `import/export` modules, arrow functions, and Promises before tackling:

| Topic | What to Understand | Application |
| --- | --- | --- |
| `type`, `interface` | Describing data shapes and function signatures | React props, entity data, plugin configs |
| Union, literal types | Restricting values to explicit states | Loading/error states, environment types |
| Optional properties, `?.`, `??` | Handling potentially absent fields | Incomplete Catalog descriptors |
| `Readonly` and immutable updates | Preventing accidental mutations | UI state, input configurations |
| Generics | Preserving type relationships between inputs and outputs | Utility functions, API clients, hooks |
| `unknown`, type guards | Validating data coming from outside | HTTP responses, integration payloads |
| `async/await`, `try/catch` | Handling Promises and async errors | API calls, config reads, action execution |

Example data contract for a service summary card:

~~~typescript
type Lifecycle = 'experimental' | 'production' | 'deprecated';

interface ServiceSummary {
  name: string;
  owner?: string;
  lifecycle: Lifecycle;
}

function formatSummary(service: Readonly<ServiceSummary>): string {
  const owner = service.owner?.trim() || 'Owner not declared';
  return service.name + ' - ' + owner + ' (' + service.lifecycle + ')';
}

const sample: ServiceSummary = {
  name: 'payments-api',
  owner: 'group:default/payments',
  lifecycle: 'production',
};

console.log(formatSummary(sample));
~~~

Union types help IDEs and the compiler catch invalid status strings in code. The `?` marks `owner` as optional; the function handles its absence cleanly. For data fetched from live APIs, do not rely solely on TypeScript: **static types are erased at JavaScript runtime**, so JSON payloads must be validated at runtime at trust boundaries.

### 4.2. Handling External Data and Errors

~~~typescript
interface ServiceDto {
  name: string;
  owner?: string;
}

function isServiceDto(value: unknown): value is ServiceDto {
  if (typeof value !== 'object' || value === null) return false;
  const record = value as Record<string, unknown>;

  return (
    typeof record.name === 'string' &&
    (record.owner === undefined || typeof record.owner === 'string')
  );
}

async function loadService(url: string): Promise<ServiceDto> {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }

  const data: unknown = await response.json();
  if (!isServiceDto(data)) {
    throw new Error('Invalid service payload structure');
  }
  return data;
}
~~~

This snippet demonstrates reading `unknown` and checking payload shape; production apps often use schema validation libraries with stricter constraints. Distinguish network failures, HTTP 401/403, HTTP 404, malformed payloads, and logic errors. Error logs should include enough context to trace without recording tokens, cookies, or sensitive fields.

**Practice task:** Define a type for an entity, write a type guard for JSON returned by an API, and handle both valid and malformed responses.

## 5. React: Building Extensible Plugin Interfaces

### 5.1. Essential Foundations

- **Components and JSX/TSX:** Split pages into display units with clear responsibilities.
- **Props:** Pass data and callbacks from parent to child components with strict typing.
- **State with `useState`:** Store data changing on user interaction; never mutate state objects/arrays directly.
- **Effects with `useEffect`:** Synchronize with external systems; handle request cancellation and cleanup.
- **Derived state with `useMemo` when needed:** Compute filtered lists from props/state; avoid redundant state.
- **Lists and keys:** Use stable keys when rendering collections.
- **Routing, loading/empty/error:** Ensure clear navigation and data-fetch states.
- **Accessibility:** Form labels, headings, keyboard focus, and clear status announcements.

Example simple React component filtering a service list provided by the backend:

~~~tsx
import { useMemo, useState } from 'react';

type ServiceItem = {
  name: string;
  owner: string;
};

export function ServiceList({
  services,
}: {
  services: readonly ServiceItem[];
}) {
  const [query, setQuery] = useState('');

  const visible = useMemo(
    () =>
      services.filter(service =>
        service.name.toLowerCase().includes(query.trim().toLowerCase()),
      ),
    [services, query],
  );

  return (
    <section aria-label="Service list">
      <label htmlFor="service-search">Find service</label>
      <input
        id="service-search"
        value={query}
        onChange={event => setQuery(event.target.value)}
      />
      {visible.length === 0 ? (
        <p>No matching services found.</p>
      ) : (
        <ul>
          {visible.map(service => (
            <li key={service.name}>
              {service.name} — {service.owner}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
~~~

This component can be embedded in a page or plugin once data is loaded. Real applications must also handle loading states, API errors, and pagination for large lists. Using service name as the key assumes uniqueness; if names collide across namespaces or kinds, use the full entity reference.

### 5.2. Connecting React to the Backstage Ecosystem

When building frontend plugins, beyond pure React you need to understand **frontend plugins**, **extensions**, **routes**, **utility APIs**, and how the app registers features. In modern Backstage, the frontend system provides extension and API mechanisms to integrate plugins into the app. Older projects may use legacy frontend registration APIs; do not mix examples across API generations without checking versions.

Scenario example: an entity page needs to show CI pipeline status. The UI receives the entity identifier, queries an appropriate backend/API, and renders states for "loading", "not configured", "pipeline failed", and "succeeded." The backend or an appropriate proxy holds credentials when calling third-party APIs. Permission to view pipeline details must match organizational policies.

**Practice task:** Write a service list filter, add async loading/error states, test keyboard navigation, and explain where this code lives in a frontend plugin.

## 6. Node.js, HTTP, and Package Management

### 6.1. Distinguishing Runtime and Build Environments

Node.js executes JavaScript on the server; TypeScript is typically compiled or transformed via a toolchain before running. The Backstage backend runs on Node.js and can expose routes/APIs, call Git/CI/CD systems, query databases, write logs, and run background jobs.

Key concepts:

- **Event loop and async I/O:** Perform HTTP or database calls asynchronously; heavy CPU work can degrade responsiveness.
- **HTTP:** URLs, methods, headers, bodies, status codes, authentication, timeouts, and retries.
- **Environment/config:** Separate local/staging/production configs; inject secrets via managed mechanisms.
- **Error handling:** Catch errors at proper boundaries, return appropriate status codes, and avoid leaking sensitive stack traces to clients.
- **Dependencies:** Understand direct/transitive packages, lockfiles, version compatibility, and upgrade risks.
- **Workspaces/monorepo:** One repository can contain the frontend app, backend, multiple plugins, and shared libraries.

### 6.2. Development Tools to Verify

Backstage uses Yarn; supported Node.js and Yarn versions vary by Backstage release. Check **official guides and the repository's own configuration files** before installing, rather than picking versions by habit. Verification commands:

~~~bash
git --version
node --version
corepack --version
yarn --version
docker --version
~~~

Typical workflow in an initialized Backstage repository:

~~~bash
yarn install --immutable
yarn start
~~~

`yarn install --immutable` enforces installing exact locked dependencies and fails if the lockfile would change. `yarn start` is the common startup script at the root of a Backstage app; always inspect `package.json` and project docs since scripts can differ. Local Backstage sample configs typically serve the frontend on port **3000** and backend on **7007**; ports can be customized.

On Windows, official Backstage installation guides recommend a Unix-like environment such as WSL for development workflows. Ensure permissions to install dependencies, native build tools, Git, Docker where needed, and sufficient disk and RAM for packages. Do not force builds on an incompatible Node version simply because `install` appears to start.

### 6.3. Understanding the Boundary Between Frontend and Backend

Example endpoint reading organizational CI information:

~~~text
Browser / React UI
    |
    | Authenticated request
    v
Backstage backend plugin
    |
    | Uses server-side credentials, validates input and scope
    v
CI/CD provider API
~~~

Never embed a CI provider access token in React code or in config files sent to the browser. The backend must verify caller identity, constrain actions, validate URLs/inputs appropriately, enforce timeouts, handle rate limits, and normalize errors. When extending with modules or plugins, use services and extension points matching your project's backend generation.

**Practice task:** Trace from a button click in React to an external API call from the backend; identify where secrets live and where permissions are checked.

## 7. Systems and Operations Knowledge to Prepare

### 7.1. Linux, Networking, and Containers

Learners should be comfortable in a terminal reading environment variables, file permissions, processes, ports, and logs. Understand networking components such as DNS, HTTP/HTTPS, TLS certificates, reverse proxies, ingress, and outbound connectivity to PostgreSQL and external APIs.

Docker packages an application alongside its runtime and dependencies. Distinguish **image** (packaged artifact), **container** (running process), **volume** (persistent storage), **network**, and **environment variables**. Building an image does not mean the app is ready to serve: verify configuration, database access, secrets, and startup readiness.

For Kubernetes, know how to inspect core resources:

| Resource / Concept | Role When Running Backstage |
| --- | --- |
| `Deployment` | Manages backend replica count and rollouts |
| `Pod` | Container execution unit; inspect logs, restarts, and crash states |
| `Service` | Provides a stable endpoint to reach pods |
| `Ingress` / Gateway | Exposes the portal over HTTPS and routes requests |
| `ConfigMap` / `Secret` | Injects configuration and secrets via environment mechanisms |
| `PersistentVolume` / managed database | Preserves data across pod replacements; PostgreSQL needs a dedicated backup strategy |
| Probes / resource requests, limits | Health checks, resource scheduling, and safe rollouts |

Common **read-only inspection** commands when holding access to the relevant namespace:

~~~bash
kubectl get deployments,pods,services -n backstage
kubectl describe deployment backstage -n backstage
kubectl logs deployment/backstage -n backstage --tail=100
kubectl rollout status deployment/backstage -n backstage
~~~

These examples use `backstage` as the namespace/deployment name; real environments may differ. Be able to distinguish image pull errors, missing environment variables, database connection failures, failed readiness probes, and plugin initialization errors.

### 7.2. PostgreSQL and Data Persistence

Backstage can run demos on SQLite in development. Production deployments typically prefer **PostgreSQL**. Know:

- Connection strings, host/port, authentication, and TLS for database connections.
- Schema migrations when plugins or Backstage versions change.
- Backups, restores, restore drills, and retention policies.
- Connection pool limits, timeouts, and least-privilege app database accounts.
- Distinguishing data persisted in the database from authoritative metadata in Git providers; never assume the database replaces Catalog source of truth entirely.

### 7.3. Identity, Authorization, and Security

Distinguish three concepts:

1. **Authentication:** Who is the user? Typically integrated via SSO with an appropriate identity provider.
2. **Identity mapping:** Which Backstage `User`/`Group` entity corresponds to the authenticated identity?
3. **Authorization:** What can the user read, create, modify, or execute?

Example: `spec.owner: group:default/payments` states that the Payments group owns a service; this is **not sufficient to automatically grant** the team rights to run a repository-creating Software Template or read credentials. Sensitive actions require explicit authorization policies.

Principles to apply:

- Use least privilege for Git, CI/CD, cloud, and Kubernetes integration tokens; prefer short-lived tokens where possible.
- Store secrets in a secret manager or platform secret mechanism; never commit secrets to Git, print them to logs, or bundle them in the frontend.
- Enforce HTTPS, verify SSO origins/redirect URIs, and align frontend/backend base URLs.
- Gate Software Template actions, especially actions that create repositories, alter infrastructure, or call external services.
- Maintain procedures for credential rotation, access revocation, dependency patching, and incident response.

### 7.4. CI/CD and Observability

A pipeline can run linting, typechecking, tests, builds, dependency/image scanning, and deploy images to approved environments. Understand each step's results, build artifacts, versions/tags, rollbacks, and deployment promotion.

For incident investigation, include at minimum:

- **Logs:** Record plugin/module names, error codes, and correlation/request IDs where appropriate; never log secrets.
- **Metrics:** API latency, error rates, CPU/memory usage, database connections.
- **Traces:** Correlate requests across frontend, backend, and external integrations where supported.
- **Alerts/runbooks:** Describe symptoms, checks, mitigation steps, and accountable owners.

When adding a plugin, test more than whether the UI renders; verify behavior when external APIs are slow, unauthorized, return 429/500, or omit expected fields.

## 8. Practice Exercise Connecting All Skills

Scenario: The Platform team wants to display `payments-api`, show its owner, link its documentation, and view a metric from the CI pipeline. You can practice in an isolated Backstage lab/repository following these steps:

| Step | Task | Completion Criteria |
| --- | --- | --- |
| 1. Git + Catalog | Create a branch, add `catalog-info.yaml` with `name`, `type`, `lifecycle`, `owner` | Valid YAML; owner explained; PR describes the change |
| 2. TechDocs | Create Markdown and docs config following the sample project's TechDocs guide | Docs build and link from the entity |
| 3. TypeScript | Define types for pipeline status and validate external JSON | Valid payloads handled; malformed data raises clear errors |
| 4. React | Build a component displaying service, owner, and loading/error states | UI does not freeze on API errors; accessible via keyboard |
| 5. Backend | Write or configure an authenticated integration point with timeouts and server secrets | Credentials never reach frontend; API errors return proper codes/logs |
| 6. Operations | Start the lab, inspect logs, health, and resource requests; outline production rollout | Frontend/backend/database boundaries and rollback plan identified |

The connections between steps matter most: Git manages metadata and docs; TypeScript clarifies data contracts; React delivers the UI; Node.js integrates external systems; operations and security keep the experience reliable.

**Failure scenarios to simulate in the lab:** Missing `spec.owner`; owning group missing from Catalog; pipeline API returning 403; network timeout; missing backend secret; database unavailable; UI empty state. For each failure, record **symptom → where to check → root cause → how to verify the fix**.

## 9. Common Confusions

| Confusion | Accurate Understanding |
| --- | --- |
| "Knowing Git means knowing `git add .` and `git commit`." | You also need diffs, staged changes, reviews, conflicts, and awareness of impacts on CI/shared branches. |
| "TypeScript guarantees API JSON matches the type." | TypeScript checks only at dev/compile time; external payloads must be validated at runtime. |
| "If a React component can call an external API, no backend is needed." | Depends on the flow; when secrets, permission enforcement, or normalization are needed, use a proper server boundary. |
| "Node.js is a package manager." | Node.js is the runtime; Yarn/npm manage packages and scripts. |
| "Declaring an owner grants permissions." | Owner is a Catalog accountability relation; authorization needs separate policies. |
| "Backstage demo with SQLite is good enough for production." | Demo and production have different requirements; production typically uses PostgreSQL with backup/restore. |
| "Putting a token in an environment variable is completely safe." | Storage, scopes, logs, rotation, and secret read permissions must also be protected. |
| "Pod Running means the portal is healthy." | Check readiness, APIs, database, integrations, errors, and end-user experience. |
| "Every Backstage version uses the same plugin APIs." | Frontend/backend plugin APIs evolve across versions; check guides matching your project's dependencies. |

## 10. Self-Assessment Checklist Before Studying Plugins and Deployment

Check items off when you can **perform them hands-on**, not merely after reading concepts:

- [ ] Create a branch, make scoped commits, inspect diffs, open a PR, and resolve a merge conflict.
- [ ] Read/write Catalog entity metadata and explain `kind`, `metadata.name`, `spec.owner`, and entity references.
- [ ] Write a TypeScript `type` or `interface` with optional fields, union types, and an `async` function with error handling.
- [ ] Use `unknown` and validate JSON payloads at API boundaries.
- [ ] Build a React component with props, state, keyed lists, and empty/error states.
- [ ] Explain how frontend, backend, and plugins communicate over APIs.
- [ ] Check Node/Yarn versions and run appropriate scripts in a sample Backstage repository.
- [ ] Read backend logs, distinguish HTTP 401/403/404/429/500, and recognize timeout failures.
- [ ] Explain the roles of Docker, Kubernetes Deployment/Service/Ingress, and PostgreSQL.
- [ ] Distinguish authentication, identity mapping, authorization, and owner metadata.
- [ ] Identify where secrets belong, how to scope tokens, and how to recover from failed deployments.
- [ ] Outline a path from reviewed PR through CI/CD to a portal with logs, metrics, and operational runbooks.

If any item is not yet met, practice that exact skill with a small example before moving to complex plugins. Once the checklist is complete, you have the foundation for deeper lessons on Catalog ingestion, Software Templates, TechDocs, DevOps integrations, plugin development, and portal operations.

## Official References

- [Backstage — Architecture overview](https://backstage.io/docs/overview/architecture-overview/): frontend, backend, plugins, and database.
- [Backstage — Standalone installation](https://backstage.io/docs/getting-started/): development environment, Node.js, Yarn, and launching a sample app.
- [Backstage — Frontend system architecture](https://backstage.io/docs/frontend-system/architecture/index/): frontend plugins, extensions, routes, and utility APIs.
- [Backstage — Kubernetes deployment](https://backstage.io/docs/deployment/k8s/): example configs for database, secrets, deployment, and service.
- [TypeScript Handbook](https://www.typescriptlang.org/docs/handbook/intro.html), [React Learn](https://react.dev/learn), [Node.js Learn](https://nodejs.org/en/learn), and [Git documentation](https://git-scm.com/doc): strengthen each core technology.

> **Version note:** Command examples and plugin structures must be checked against documentation for the specific Backstage version pinned in your project. This lesson focuses on foundational prerequisites and application principles, and does not replace a specific organization's production deployment procedures.
