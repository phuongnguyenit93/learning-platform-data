# Backstage Frontend, Backend, and Database Architecture

## 1. Objectives and Context

Backstage is an open-source platform for building a **developer portal**. Instead of forcing engineers to open multiple interfaces to find source code, service owners, documentation, project creation workflows, and operational status, organizations can combine those capabilities into a single self-service experience. For the **DEVOPS_BACKSTAGE** module, the core components to understand are the **Software Catalog**, **ownership metadata**, **Software Templates (Scaffolder)**, and **TechDocs**; from that foundation, you can develop plugins, integrate DevOps tools, manage identity, and deploy the portal securely.

After this lesson, learners can:

- Distinguish between the **frontend**, **backend**, and **database**; explain the responsibilities of each layer.
- Describe how **app, frontend plugins, extensions, utility APIs, and routes** compose the Backstage interface.
- Explain **backend instance, backend plugins, modules, extension points, and core services**, and why responsibilities are scoped separately across plugins.
- Distinguish source data such as `catalog-info.yaml` in Git, processed data in the database, and built TechDocs documentation in object storage.
- Trace a request from the browser through the backend to PostgreSQL and external systems; identify where authentication, authorization, configuration, and observability are applied.

### 1.1. Three Layers in a Backstage Deployment

```mermaid
flowchart LR
    U["Developer<br/>Browser"] -->|"HTTPS"| FE
    subgraph PORTAL["Backstage Application"]
        FE["Frontend (React / TypeScript)<br/>App, plugins, extensions, routes"]
        BE["Backend (Node.js / TypeScript)<br/>Plugins, modules, services, HTTP APIs"]
        FE -->|"HTTP(S) /api/*"| BE
    end
    BE -->|"Knex / SQL"| DB[("PostgreSQL<br/>Logical data isolated per plugin")]
    BE -->|"API / webhooks / polling"| SCM["GitHub / GitLab<br/>Git and CI/CD"]
    BE -->|"API"| TOOLS["Kubernetes / Cloud<br/>DevOps tools"]
    BE -->|"Read built docs"| OBJ[("S3 / GCS / Blob Storage<br/>TechDocs artifacts")]
    FE -.->|"Sign in per config"| IDP["Identity Provider"]
    BE -.->|"Verify identity / policies"| IDP
```

This is a **logical diagram**; each block does not necessarily run on a separate machine or container. A small deployment typically has one frontend application, one backend containing multiple plugins, and one PostgreSQL instance. When load increases or isolation is required, you can deploy **multiple backend instances**, each containing an appropriate set of plugins. Backstage is an aggregation and experience-orchestration layer; Git, CI/CD systems, Kubernetes clusters, or documentation storage still maintain their own lifecycles.

| Layer | Where it runs | Primary responsibilities | What should not be assigned to this layer |
| --- | --- | --- | --- |
| **Frontend** | Browser; bundle may be served via backend/CDN | Render the Catalog, template forms, documentation; navigation, calling APIs | Holding system credentials, direct SQL access, unilaterally deciding access to sensitive data |
| **Backend** | Node.js server, potentially multiple containers/pods | Provide HTTP APIs, read/write data, external integrations, task execution, and access control | Relying on browser state to protect resources |
| **Database** | SQLite or PostgreSQL and related data infrastructure | Persist plugin state, processed Catalog metadata, tasks, and internal records | Serving as the single source of truth for all Git configurations or replacing TechDocs artifact storage |

## 2. Frontend: Interface Composed from Plugins

### 2.1. App and UI Plugins

The Backstage frontend is written in **React/TypeScript**. A Backstage **app** is where an organization selects plugins, configures the UI, wires routes, sets the theme, and registers shared APIs. In a typical project structure, frontend application code resides in `packages/app`. The app connects features together; most domain functionality is provided by **frontend plugins**.

Plugins can own full pages or parts of a page:

- **Catalog** presents lists and details of entities such as `Component`, `API`, `System`, `Group`, and ownership relations.
- **Scaffolder** renders parameter forms, triggers templates, and tracks task progress.
- **TechDocs** displays technical documentation attached to an entity.
- **Kubernetes**, **Search**, or custom-built plugins add widgets, pages, and data from operational tools.

With the current **Frontend System**, the building blocks are called **extensions**. The app connects extensions into an **app extension tree**; an extension can represent a page, a navigation item, a card on an entity page, or a non-UI API. A plugin can export multiple extensions for the application to place in appropriate slots. Applications using the legacy frontend system declare routes and plugins differently; when modifying code, check which system the project uses instead of mixing both registration styles.

### 2.2. Routes and Utility APIs

**Routes** connect pages within the app while allowing a plugin to reference another plugin's route without hardcoding internal URLs. For example, a widget showing "View related APIs" can navigate to a Catalog page via route binding instead of concatenating path strings manually.

**Utility APIs** abstract frontend capabilities such as configuration, identity, calling backend APIs, or displaying notifications. For instance, the Catalog page uses an API client to fetch entities over HTTP. Changing the backend URL, adding authentication, or customizing the client is handled at the API/config layer; components do not open PostgreSQL connections directly.

Typical rendering flow:

1. The user navigates to the Catalog page in the frontend.
2. The frontend plugin calls the catalog client/HTTP API according to configuration.
3. The Catalog backend handles authentication, relevant authorization, and queries processed data.
4. The frontend receives JSON, renders the entity list, and creates links to detail pages.

Some plugins run solely in the browser and do not need a dedicated backend. For plugins requiring persistent data, data synchronization, or connections to systems that require credentials, processing resides in the backend or an external service.

## 3. Backend: Independent Plugins, Services, and Modules

### 3.1. The Backend Instance as the Deployment Unit

The Backstage backend is based on **Node.js/TypeScript**. A **backend instance** is where plugins, modules, and services are registered and started; the instance itself is the assembly host and does not implement Catalog or Scaffolder features on its own.

Illustrative example when a project has installed the corresponding packages, in `packages/backend/src/index.ts`:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

// Each line adds a backend plugin to the same instance.
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-techdocs-backend'));

backend.start();
```

This snippet demonstrates how to **assemble a backend**, not a complete production configuration. A real application must also register required dependency plugins/modules and address authentication, permissions, integrations, and corresponding configuration. When resource isolation or boundary protection is needed, Scaffolder and Catalog can be placed in separate backend instances; splitting them requires configuring URLs and network communication between them.

### 3.2. Backend Plugins, Core Services, and Modules

Units that are frequently confused with one another:

| Concept | Purpose | Example |
| --- | --- | --- |
| **Backend plugin** | Owns a server-side feature and its API surface | `catalog`, `scaffolder`, `techdocs` |
| **Core service** | Provides infrastructure capabilities to plugins via dependency injection | Logger, configuration, database, HTTP router, scheduler, cache |
| **Extension point** | Contract exposed by a plugin for extensions to register behavior | Adding an entity provider to Catalog; adding a custom action to Scaffolder |
| **Backend module** | Extends a plugin through an extension point | Integrating an entity source from SCM; adding an internal template action |
| **Backend instance** | Assembles and runs plugins, modules, and services | A process serving `/api/catalog`, `/api/scaffolder`, etc. |

Backend plugins operate with **independent boundaries**: other plugins should not directly call a plugin's internal implementation objects. When inter-plugin communication is needed, use network APIs following supported contracts. A module attaches to **a target plugin** via an extension point and is deployed in the same backend instance as that plugin.

Services are provided via **service references** and dependency injection, avoiding having each plugin implement its own logging, database connections, or config reading differently. A simplified example of a custom-built plugin:

```ts
import { coreServices, createBackendPlugin } from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const healthPlugin = createBackendPlugin({
  pluginId: 'portal-health',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        httpRouter: coreServices.httpRouter,
      },
      async init({ logger, httpRouter }) {
        const router = Router();
        router.get('/health', (_req, res) => {
          res.json({ status: 'ok' });
        });
        httpRouter.use(router);
        logger.info('portal-health plugin initialized');
      },
    });
  },
});
```

When this plugin is installed and started, its HTTP router is mounted under the API prefix for the plugin ID (typically `/api/portal-health/health`). This is a basic example demonstrating **registration → dependency injection → HTTP route**. A real endpoint must enforce authentication and authorization appropriate for the served data and include proper error handling, timeouts, and logging.

### 3.3. Backend and External Systems

The Backstage backend typically performs operations requiring secrets or multiple steps: reading SCM with a token, creating repositories from templates, calling Kubernetes APIs, fetching CI/CD information, or serving TechDocs content from storage. Sensitive credentials must be supplied to the backend via secrets/environment variables or infrastructure secret management mechanisms. The frontend only receives the data and capabilities that the backend explicitly permits.

Integrating external systems directly from the frontend is possible in some well-defined cases, but concerns such as **CORS, credentials, authorization, and auditing** make the backend/proxy the standard boundary for critical integrations.

## 4. Database: Persistence and Per-Plugin Isolation

### 4.1. Role and Technology

Backstage uses a database service layer, typically paired with **Knex** for querying and managing migrations. Plugins have **logically isolated** storage scopes so that Catalog tables/migrations do not accidentally conflict with Scaffolder. Multiple logical databases can reside on the same PostgreSQL server; do not assume each plugin requires its own physical database server.

Two common options:

- **SQLite**: convenient for local development, demos, and testing; default or in-memory configurations may lose data on restart.
- **PostgreSQL**: Backstage's recommended choice for production environments, especially when durable data and multi-instance backend deployments are required.

Not every plugin needs a database; many plugins simply consume external system APIs. Backstage's database does not automatically replace Git, the Kubernetes API, or object storage.

### 4.2. Distinguishing Three Data Groups

| Data | Logical source/location | Who manages changes? |
| --- | --- | --- |
| Entity definitions such as `catalog-info.yaml` | Git repository or authoritative data source | Service-owning team, SCM system, or entity provider |
| Normalized entities, ownership relations, Catalog processing state | Catalog backend database | Catalog ingestion/processing; accessed through the Catalog API |
| Software Template task state | Scaffolder backend persistence | Scaffolder task runner and backend API |
| Source Markdown documentation | Repository alongside source code or documentation | Development team |
| Built TechDocs HTML/CSS/images | Artifact storage such as S3, GCS, Azure Blob; local storage for demos | CI/CD or TechDocs builder/publisher |
| State of Kubernetes, CI/CD, and cloud systems | Respective APIs and source systems | Operating infrastructure systems |

Key point: **the Software Catalog database stores ingested and processed entities for querying**, while YAML files in Git or an entity provider remain the authoritative source. Manually editing a Catalog row in PostgreSQL does not replace the source metadata update workflow; the next sync can overwrite it or create inconsistencies.

### 4.3. PostgreSQL Configuration Example

The `app-config.yaml` example below illustrates only the relationship between the app, backend, and database; replace domains, ports, and deployment settings with appropriate environment values:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
  listen:
    port: 7007
  cors:
    origin: https://portal.example.com
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
```

In environments behind a reverse proxy, `app.baseUrl`/`backend.baseUrl` must reflect the actual URL used by browsers and clients; API paths and proxy configuration must be consistent. `${POSTGRES_PASSWORD}` is Backstage's environment variable substitution syntax: never commit real passwords to Git. For real deployments, you must also determine the database name/SSL if needed, PostgreSQL account permissions, connection pooling, backups, migrations, and secret management.

For custom plugins, the database service is obtained via `coreServices.database`. A plugin can call `database.getClient()` to get its own Knex client and apply the plugin's migrations. Avoid creating tables in another plugin's database or querying internal Catalog tables directly, as internal schemas may change.

## 5. Real-World Data Flow: Software Catalog and Ownership Metadata

Suppose the `payments` team manages the `payments-api` service and places a `catalog-info.yaml` file in the repository:

```yaml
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
  system: checkout
```

`spec.owner` expresses **metadata ownership** as a `Group` entity reference; it does not automatically grant full system permissions or replace authorization mechanisms. For links to resolve completely, the `Group` (`payments`) and `System` (`checkout`) entities must also be declared/ingested into the Catalog according to the organization's setup.

Data flow from Git to the UI:

```mermaid
sequenceDiagram
    participant Git as Git/metadata source
    participant Provider as Entity Provider
    participant Processor as Policies & Processors
    participant DB as Catalog DB
    participant API as Catalog Backend API
    participant UI as Catalog Frontend

    Provider->>Git: Read catalog-info.yaml / sync source
    Git-->>Provider: Raw entity
    Provider->>DB: Ingest entity
    Processor->>DB: Read and process raw data
    Processor->>DB: Stitch entity, relations, and errors
    UI->>API: GET /api/catalog/entities
    API->>DB: Query final entity
    DB-->>API: Metadata / relations
    API-->>UI: JSON entities
```

In real deployments, ingestion, processing, and stitching usually run **asynchronously/on a schedule**; the diagram shows logical order rather than implying that every page load runs the entire pipeline. The Catalog supports entity providers, policies, and processors to collect, validate, enrich relations, and merge data. Only after processing is the final entity served through the API.

For example, the frontend may receive JSON from an illustrative endpoint:

```http
GET /api/catalog/entities?filter=kind=component
```

When a team changes `spec.owner` from `payments` to another group in Git, the frontend does not edit PostgreSQL directly. After the Catalog sync succeeds, the entity page displays the updated owner. **Sync delays, policy/processor errors, or missing referenced entities** are common causes when ownership relations appear incorrect in the UI.

## 6. Self-Service Flows: Software Templates and TechDocs

### 6.1. Software Templates (Scaffolder)

An engineer creating a new service typically follows this flow:

1. Open the template in the Scaffolder frontend and enter the service name, owner, and target repository.
2. The frontend sends a task creation request to the Scaffolder backend.
3. The backend authenticates/checks permissions, runs registered **template actions**, and uses appropriate integration credentials to generate code, commit/push, or open a pull request.
4. Scaffolder stores task progress and outputs in backend persistence; the frontend displays logs and status.
5. If the template generates `catalog-info.yaml` and registers the appropriate location, the Catalog later ingests the new entity, and the service appears on the Catalog page.

Clicking "Create" in the UI **does not mean** the service is already running in Kubernetes. The template only automates the declared steps (generating code, registering the entity, triggering pipelines, provisioning via actions, etc.). Actual deployment requires wiring to CI/CD tools and appropriate authorization mechanisms.

### 6.2. TechDocs

TechDocs separates **source documentation**, the **build step**, and the **read path**:

```mermaid
flowchart LR
    MD["Markdown + mkdocs.yml<br/>in Git"] -->|"CI/CD build<br/>MkDocs / techdocs-cli"| ART["Static site artifacts"]
    ART -->|"Publish"| STORAGE[("Object storage<br/>S3 / GCS / Blob")]
    UI["TechDocs frontend<br/>Reader"] -->|"Entity ref + path"| TD["techdocs-backend"]
    TD -->|"Read content"| STORAGE
    TD -->|"Return HTML/CSS/images"| UI
```

For production environments, the recommended approach is to **build documentation in CI/CD**, publish artifacts to object storage, and let `techdocs-backend` serve content to the frontend. Local environments can run the builder and publisher on the backend host, but storing artifacts on a single pod's filesystem makes sharing difficult during scaling or restarts. The `backstage.io/techdocs-ref` field links an entity to its source documentation location; resolution and building depend on TechDocs configuration.

Therefore, PostgreSQL may hold Catalog metadata pointing to the documentation, while **the built HTML** lives in object storage. Adding a TechDocs page does not mean storing all Markdown or HTML inside Catalog database tables.

## 7. Plugin Design: Where Should Code Live?

When integrating a new DevOps tool, choose where processing belongs based on the nature of the work:

| Requirement | Appropriate location | Reason |
| --- | --- | --- |
| Add a "Build status" card to the entity page | Frontend plugin/extension | UI needs to render entity-scoped data |
| Fetch status from CI/CD using an internal access token | Backend plugin or managed service | Protects secrets, enforces permissions, timeouts, and retries |
| Automatically register entities from an SCM source | Catalog backend module/entity provider | Uses Catalog's ingestion extension point |
| Add a standard repository provisioning action | Scaffolder backend module/custom action | Runs in backend task context with controlled credentials |
| Store domain configuration for a custom plugin | Database service within that plugin | Isolated data boundary, independent migrations |
| Create technical documentation pages | Markdown + TechDocs pipeline | Documentation-as-code and artifact builds |

A frontend plugin can provide UI without its own database; a backend plugin may simply call external APIs; a module extends an existing plugin when an appropriate extension point exists. Evaluate ownership boundaries before creating another backend or database table.

## 8. Deployment and Operational Controls

### 8.1. Topology from Local to Production

**Local/POC** setups typically run the frontend dev server, Node.js backend, and SQLite (possibly in-memory), plus test external systems. This enables rapid plugin development, but in-memory data and pod-local documentation do not meet durability requirements.

**Production** setups typically serve the frontend via the backend or a static asset/reverse proxy layer, run the backend on containers/Kubernetes, use backed-up PostgreSQL, object storage for TechDocs, and a secret manager for tokens/credentials. Each plugin uses required core services; when running multiple replicas, avoid relying on a single process's in-memory state for shared tasks.

Operational characteristics to verify:

- **Traffic and availability:** multiple backend replicas, health checks, PostgreSQL connection pools, resource limits, and integration timeouts.
- **Data:** persistence, backup/restore, migrations, database account permissions, and connection count monitoring.
- **Catalog sync:** entity provider sources, refresh schedules, processing errors, metadata update lag, and entity relations.
- **TechDocs:** artifact read permissions, publisher, caching; avoid storing artifacts only on a single pod's filesystem when scaling is needed.
- **Observability:** logs with correlation/context, appropriate metrics, and tracing where possible; never log secrets.

### 8.2. Authentication, Identity, and Access Control

Distinguish three layers:

1. **Authentication:** users sign in through a configured identity provider such as OAuth/OIDC; Backstage resolves user identity and links it to corresponding entity information.
2. **Authorization:** the backend and permission policies determine who can read or perform actions, especially in Catalog, Scaffolder, and custom plugins. Hiding a button on the frontend alone is not a security control.
3. **Credentials for external systems:** SCM, Kubernetes, or cloud tokens should follow least privilege, be stored and used in the backend/secret store, and have actions audited when needed.

Do not assume `spec.owner` in the Catalog serves as a full access control list; `owner` models metadata relationships, whereas execution permissions must rely on enforced policies. Configure proper TLS/reverse proxy settings, control CORS, sign-in origins, callback URLs, and per-integration permissions.

## 9. Layer-by-Layer Troubleshooting

| Symptom | Layer to check first | How to isolate |
| --- | --- | --- |
| Page shows 404 or frontend component fails to render | App, route, frontend plugin | Is the plugin/extension registered? Is the route wired into the app? |
| UI loads, but `/api/catalog` returns 401/403 | Auth / permissions / backend | Is the token/identity sent properly? Is a backend policy denying access? |
| API returns 500 or migration errors | Backend / database | Plugin logs, PostgreSQL connectivity, schema permissions, and migration version |
| Entity does not appear after committing metadata | Catalog ingestion/processing | Are providers/locations reading the file? Validation errors, SCM permissions, sync schedule? |
| Incorrect owner or relation | Source metadata and Catalog processing | Check `spec.owner`, `Group` references, relations, and processing errors |
| Template runs, but repository is not created | Scaffolder backend / SCM integration | Task logs, action, token permissions, destination, and external API errors |
| TechDocs opens on entity, but reports docs not found | TechDocs backend / artifact storage | Annotations, CI build, publisher, object read permissions, and artifact path |
| CI/CD plugin hits CORS or timeouts | Frontend–backend–external system path | Is the client calling the right API/proxy? Check network egress and timeouts |

Start at the point where **data or the action originates** and follow the API path to the owning layer. For example, a Catalog page failing because PostgreSQL lost connectivity cannot be fixed by changing a React component; conversely, an endpoint returning valid JSON while a card fails to appear is usually a frontend or route-wiring issue.

## 10. Architecture Practice Exercise

**Scenario:** A company wants a `payments-api` page to display the owner, view TechDocs, observe CI/CD status, and quickly scaffold similar services.

Design a verifiable solution:

1. Place `catalog-info.yaml` and owner metadata in the repository. Declare the appropriate `Group` entity and configure Catalog ingestion.
2. Use the Catalog frontend/backend to display entities and relations; do not create a manual PostgreSQL table just to duplicate YAML fields.
3. Store Markdown alongside the repository, build TechDocs in CI, and publish artifacts to object storage; attach the `backstage.io/techdocs-ref` annotation.
4. Build a CI/CD status frontend card that calls a backend API/integration with securely stored tokens and returns only permitted information.
5. Create a Software Template with owner, repository, and language parameters; the Scaffolder backend runs provisioning actions, and the Catalog subsequently ingests the new entity.
6. Test failure modes across each layer: does updating the owner in Git propagate after sync; where do expired CI tokens surface errors; what breaks if database connectivity drops; what does the UI display if TechDocs artifacts are deleted.

**Completion criteria:** learners clearly identify which data originates from Git, which data is persisted by Backstage, which component executes each API call, where secrets live, and the authorization steps. If you change a frontend plugin without being able to explain the accompanying backend/database impact, review the responsibility diagram before implementing.

## 11. Core Principles to Keep

- **Frontend** coordinates the experience and calls APIs; **backend** handles privileged logic, integrations, and tasks; **database** holds state serving plugins.
- **Plugins** are the packaging unit for features. Core services reuse infrastructure; backend modules extend plugins via extension points; backend instances are deployment units.
- **Source Catalog metadata** typically comes from Git/providers; processed entities are stored and served via the Catalog API. Owner metadata is distinct from execution permissions.
- **Scaffolder** provisions resources via declared actions. **TechDocs** serves built content, typically via object storage in production.
- **PostgreSQL and secret management** are critical when deploying a secure, durable, multi-replica portal. Monitor both the metadata sync pipeline and external systems, not only frontend status.

## References

- [Backstage — Architecture overview](https://backstage.io/docs/overview/architecture-overview/): frontend/backend/database layers, plugins, core services, and database isolation.
- [Backstage — Frontend System Architecture](https://backstage.io/docs/frontend-system/architecture/index/): app, extensions, plugins, Utility APIs, and routes.
- [Backstage — Backend Instances](https://backstage.io/docs/backend-system/architecture/backends/) and [Backend Services](https://backstage.io/docs/backend-system/architecture/services/): assembling backend instances and dependency injection.
- [Backstage — Database](https://backstage.io/docs/getting-started/config/database/): configuring PostgreSQL for Backstage.
- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): ingestion, processing, and stitching in the Catalog.
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/): building, publishing, storing, and serving documentation.
