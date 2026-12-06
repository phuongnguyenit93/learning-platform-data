# Choosing a Deployment Model: Backend Serving Frontend or Split Components

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Deployment  
> **Objective:** Select a Backstage deployment topology suited to your scale, performance, and operational requirements. This lesson compares a backend serving the frontend, a separate static frontend, a horizontally scaled backend, and a backend split by plugin groups; it also explains routing, discovery, databases, containers, Kubernetes, and the migration path.

## 1. Why choose a topology before deploying?

Backstage is a developer portal consisting of a frontend app, backend plugins, core services, and supporting data systems. In a development environment, the frontend and backend usually run as two separate processes for convenient hot reload. In production, these two processes can be packaged into a single deployment, split into separate deployments, or have the backend divided into multiple service groups.

The topology determines:

- Which path browser requests take to reach the frontend and backend.
- Which component serves the application's static files.
- Which backend owns each plugin and handles its corresponding APIs.
- How backend replicas share the database, cache, and search service.
- Which discovery mechanism plugins use to locate other backend addresses.
- How deployment, scaling, rollback, observability, and incident handling work.

There is no single topology that fits every organization. Start from the number of users, API traffic volume, Catalog processing load, Scaffolder tasks, isolation requirements, and the operational capacity of the platform team.

## 2. Components in a Backstage deployment

| Component | Responsibility | Where it can be deployed |
| --- | --- | --- |
| Frontend app | React UI, navigation, and frontend plugins | Backend app server, NGINX, CDN, or static hosting |
| Backend app | Initializes the backend instance and registers plugins/modules | One or more containers/processes |
| Backend plugins | APIs, business logic, Catalog, Scaffolder, TechDocs, Search, Auth integrations | A single shared backend or separate backends |
| Database | Stores plugin-managed state | PostgreSQL or a supported DBMS, usually an external service |
| Cache/search | Reduces load and serves queries | Redis/Valkey, search engine, or dedicated services when needed |
| Ingress/reverse proxy | TLS termination, routing, and load balancing | Kubernetes Ingress, gateway, or load balancer |
| Object storage | Stores artifacts such as built TechDocs | S3, GCS, Azure Blob, or an equivalent service |

The frontend and backend are two distinct deployment roles. A backend package aggregates plugins and core services; plugins still maintain their own logical boundaries and communicate over HTTP. One backend instance can host multiple plugins, and a plugin can be deployed across multiple replicas.

## 3. Four common topologies

The main options can be grouped into four models. They can be combined with one another:

~~~mermaid
flowchart TD
  Choice{"Choose topology"}
  Combined["1. Frontend served by backend"]
  Static["2. Separate static frontend"]
  Replicas["3. Single backend, multiple replicas"]
  Split["4. Multiple backends by plugin group"]
  Choice --> Combined
  Choice --> Static
  Choice --> Replicas
  Choice --> Split
  Combined --> Note1["Simple, fewer components"]
  Static --> Note2["CDN/static hosting, build-time config"]
  Replicas --> Note3["Horizontal scaling, shared external state"]
  Split --> Note4["Workload isolation, complex discovery and routing"]
~~~

- **Backend serving frontend:** a single backend deployment serves both APIs and the static frontend via the App Backend plugin.
- **Separate static frontend:** the frontend is built into a static bundle and served by NGINX/CDN; the backend only serves APIs.
- **Single backend, multiple replicas:** multiple identical instances run behind a load balancer and share a database and external services.
- **Multiple backends by plugin group:** Catalog, Search, Scaffolder, TechDocs, or domain groups run on separate backend deployments.

Choosing a separate frontend and splitting the backend into multiple plugin groups are two independent decisions. You can keep a single shared backend while separating the frontend; or keep the frontend served by a backend while splitting the backend into multiple deployments behind a gateway/reverse proxy.

## 4. Model 1 — Backend serving both frontend and APIs

This is the common default model for a Backstage application created with create-app. The backend installs the `@backstage/plugin-app-backend` plugin, which serves the static frontend app alongside the backend APIs.

~~~mermaid
flowchart TD
  Browser["Browser"]
  Ingress["HTTPS Ingress / Load Balancer"]
  Backend["Backstage backend<br/>App Backend + API plugins"]
  DB[("PostgreSQL")]
  Cache[("Cache / Search if needed")]
  Browser --> Ingress --> Backend
  Backend --> DB
  Backend --> Cache
~~~

Advantages:

- A single image and a single backend deployment to build, release, and operate.
- The same origin serves both frontend and APIs, usually eliminating the need to configure CORS for browsers.
- App Backend can inject frontend configuration using Backstage's runtime mechanism.
- Fewer network components and fewer discovery points to configure.
- Suitable for new portals, small-to-medium scale, and operations teams wanting to keep the architecture simple.

Trade-offs:

- Frontend static traffic passes through the backend process.
- The frontend and backend share the same release cycle.
- Scaling for frontend traffic also increases backend replicas even when API workload has not grown proportionally.
- If a plugin is resource-intensive, it can affect other plugins in the same backend instance.

Example backend entrypoint:

~~~typescript
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-search-backend'));

// App Backend serves the frontend and should be registered last.
backend.add(import('@backstage/plugin-app-backend'));

backend.start();
~~~

Register App Backend after the API plugins because it serves frontend content and handles fallback for HTML5 navigation. Check the application's actual entrypoint structure, as some apps may register additional modules or plugins.

## 5. When should you start with the backend-serving-frontend model?

Choose this model when:

- The portal is newly deployed and there are no metrics proving the frontend needs to be separated.
- One platform team is responsible for both frontend and backend.
- Static asset traffic does not yet put significant pressure on the backend.
- You want to minimize the number of deployments, routes, and release pipelines.
- You need App Backend's simple runtime config mechanism.

Do not split out the frontend merely because the frontend and backend are two different packages in the monorepo. Package boundaries in source code do not have to become deployment boundaries.

## 6. Model 2 — Separate static frontend, backend serving only APIs

When you want to serve static assets from a CDN or static hosting, you can build the frontend into a static directory and deploy it separately. The backend continues running the API plugins.

~~~mermaid
flowchart TD
  Browser["Browser"]
  CDN["CDN / NGINX<br/>Frontend static bundle"]
  Ingress["Ingress / API Gateway"]
  Backend["Backstage backend<br/>API plugins"]
  DB[("PostgreSQL")]
  Browser --> CDN
  Browser --> Ingress
  Ingress --> Backend
  Backend --> DB
~~~

Benefits:

- A CDN can cache static assets close to users.
- The frontend can scale and release independently from the API backend.
- Static traffic does not consume backend connection or process capacity.
- The backend deployment focuses on APIs, integrations, and business logic.

In return:

- You must manage two artifacts/deployments.
- You must configure routing between the static host and backend APIs.
- You must synchronize public URLs, auth callbacks, CORS if using different origins, and cache headers.
- Frontend config is no longer injected at runtime by App Backend; frontend configuration must be provided when building the bundle.

## 7. Properly detaching App Backend

Per Backstage's Docker guide, when the frontend is served separately, perform the following steps:

1. Remove the App Backend plugin registration file if the application has one, for example `packages/backend/src/plugins/app.ts`.
2. Remove the `backend.add(import('@backstage/plugin-app-backend'))` registration line from the backend entrypoint.
3. Remove the `@backstage/plugin-app-backend` dependency and the app workspace dependency from `packages/backend/package.json` if they are no longer used in the backend.
4. Build the frontend package into a static bundle.
5. Place the frontend output directory, typically `packages/app/dist`, into NGINX or static hosting.
6. Configure a reverse proxy so API requests are routed to the backend.

If the app workspace dependency remains in the backend, the frontend may continue to be built/bundled alongside the backend even after App Backend is removed. Inspect the dependency graph and image contents after detaching.

## 8. Building and serving the static frontend

In an application using Backstage CLI package roles, frontend production bundling generates a web bundle inside the frontend package's `dist` directory. With a standard app package, you can invoke the workspace build script:

~~~bash
yarn --cwd packages/app build
~~~

Check the scripts in `packages/app/package.json` and use the repository's exact Node/Yarn version. Do not use a library package build command instead of frontend bundling; the frontend package has the `frontend` role and is processed by the CLI as an app bundle.

Minimal NGINX example:

~~~nginx
server {
  listen 8080;
  server_name _;

  root /usr/share/nginx/html;
  index index.html;

  location / {
    try_files $uri $uri/ /index.html;
  }
}
~~~

Copy the contents of `packages/app/dist` into the NGINX image's document root. The `try_files` directive supports SPA client-side routing when a browser loads a URL directly, such as `/catalog/default/component/payments-api`.

In production, add cache headers by asset type. Unhashed filenames such as `index.html` need short caching or no-cache so browsers receive new versions. Assets with hashes in their filenames can be cached longer because content changes produce new URLs.

## 9. Frontend configuration when separated from the backend

When App Backend serves the frontend, frontend configuration can be injected at runtime. With static hosting, frontend config is baked into the bundle during the build process.

This leads to three rules:

- Build the bundle with the exact frontend config for the target environment, or design a tested custom config bootstrap mechanism.
- Any value received by the frontend can be viewed by users; only include public configuration in the bundle.
- Secrets, database passwords, OAuth client secrets, and integration tokens must only be configured in the backend/secret manager.

Example public frontend config:

~~~yaml
app:
  title: DEVOPS_BACKSTAGE
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
~~~

This example only illustrates public URLs. Actual config keys also depend on installed plugins and the application's schema. Never put secrets into frontend config just because the build requires those keys.

If the same frontend bundle is used across multiple environments, clearly define how runtime config is securely injected. This is a custom deployment concern; do not assume the default bundle will automatically re-read the entire `app-config.yaml` from the backend once App Backend is detached.

## 10. Routing frontend and API through the same origin

A simple deployment approach is for the static frontend and backend API to share the same hostname:

~~~text
Browser
  |
  | HTTPS https://portal.example.com
  v
Ingress / Reverse proxy
  |-- /, /static/* ------> CDN / NGINX
  |
  |-- /api/* ------------> Backstage backend Service
                              |
                              +--> PostgreSQL
                              +--> Redis / Search
                              +--> SCM / CI/CD / Kubernetes
~~~

Same-origin avoids most CORS configuration between the frontend and Backstage APIs. The Ingress still needs to route properly:

- Static `/` routes and asset paths go to the frontend.
- `/api/*` API routes go to the backend.
- Published callback/webhook URLs must point to the appropriate public endpoints.
- WebSocket or streaming endpoints, if used by plugins, must be properly supported by the proxy.

If the frontend and backend use two different origins, configure the CORS allowlist for the exact origins, enable credentials only when needed, and test auth callbacks. CORS does not replace authentication or network access control.

## 11. Model 3 — Single backend, multiple replicas behind a load balancer

If backend responses are slow or high availability is required, the simplest way to scale is usually running multiple identical instances behind a load balancer.

~~~mermaid
flowchart TD
  Users["Users / Frontend"]
  LB["Load Balancer"]
  A["Backstage backend replica 1"]
  B["Backstage backend replica 2"]
  C["Backstage backend replica 3"]
  DB[("Shared external PostgreSQL")]
  Cache[("Shared cache / search services")]
  Users --> LB
  LB --> A
  LB --> B
  LB --> C
  A --> DB
  B --> DB
  C --> DB
  A --> Cache
  B --> Cache
  C --> Cache
~~~

The replicas run the same application version and the same set of plugins. They share an external database and the same cache/search service if present. Backend plugins use the database to coordinate state and work across instances.

In Kubernetes, scaling can begin by increasing `spec.replicas`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
  namespace: backstage
spec:
  replicas: 3
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      containers:
        - name: backstage
          image: registry.example.com/platform/backstage:1.0.0
          ports:
            - name: http
              containerPort: 7007
          envFrom:
            - secretRef:
                name: backstage-secrets
~~~

This is an illustrative Deployment snippet. In a real environment, add resource requests/limits, security context, probes pointing to enabled health endpoints, a rollout strategy, and appropriate secret management.

## 12. The backend must be stateless at the instance level

To scale horizontally safely:

- Do not hold unique business state in the memory of a single replica.
- Use external PostgreSQL for persistent data.
- Use a shared cache if replicas need the same cache namespace.
- Use shared object storage for artifacts that multiple replicas must read.
- Ensure uploaded or generated files do not exist solely on a single pod's local filesystem.
- Review scheduler/task concurrency and idempotency when running multiple replicas.
- Size timeouts and connection pools for the total number of replicas.

If each replica uses in-memory SQLite or a local file as its data source, a request routed by the load balancer to another replica may see different state or lose data after a restart.

A stateless backend does not mean all data lives in the database. It means an instance can be replaced without losing business state that needs to be preserved.

## 13. When is horizontal scaling enough?

Prefer adding replicas before splitting the backend into multiple deployments. Backstage recommends this as the simplest approach that meets most growth needs.

Monitor these signals:

- Increasing API response times.
- Slow Catalog processing, observable via the `catalog.processing.duration` metric.
- Scaffolder tasks waiting long in the queue.
- Users reporting slow page loads.
- Backend CPU/memory growing steadily with load.
- Database connection pool or query latency becoming a bottleneck.

If adding replicas does not improve performance because the database or an upstream service is already saturated, adding more backend instances can make the problem worse. Check for bottlenecks before increasing the pod count.

## 14. Model 4 — Splitting the backend by plugin groups

For large systems, you can create multiple backend packages/deployments, with each backend registering only one group of plugins.

~~~mermaid
flowchart TD
  Browser["Browser / Frontend"]
  Gateway["Reverse proxy / Gateway"]
  Core["Core backend<br/>Auth + Proxy"]
  Catalog["Catalog backend<br/>Catalog + Search"]
  Automation["Automation backend<br/>Scaffolder"]
  Docs["Docs backend<br/>TechDocs"]
  DB[("External database services")]
  Storage[("Object storage")]
  Browser --> Gateway
  Gateway --> Core
  Gateway --> Catalog
  Gateway --> Automation
  Gateway --> Docs
  Core --> DB
  Catalog --> DB
  Automation --> DB
  Docs --> DB
  Docs --> Storage
~~~

Example workload groups:

| Backend | Plugin group | Reason for splitting |
| --- | --- | --- |
| Core | Auth, Proxy, and foundational plugins | Common portal entry path |
| Catalog/Search | Catalog processors, entity providers, Search | Heavy Catalog ingestion or indexing |
| Automation | Scaffolder and task workers | Templates/tasks have distinct CPU load or queues |
| Documentation | TechDocs backend | Artifact reading, caching, and object storage access |

You do not have to split into these exact groups. Split based on your organization's actual workload, security boundaries, and release needs.

Benefits:

- Scale Catalog independently from Scaffolder.
- Deploy or roll back one plugin group with minimal impact on others.
- Isolate workload resources and credentials.
- Apply dedicated network policies to backends accessing sensitive systems.
- Easily assign team ownership and SLOs per workload.

Trade-offs:

- More backend packages, images, deployments, and pipelines.
- Requests must be routed to the correct backend.
- Discovery is required for backend-to-backend communication.
- Frontend-to-backend routing must be handled.
- Distributed request debugging, authentication, and tracing become more complex.
- Database migrations and API versions must be coordinated across groups.

## 15. Creating multiple backend packages in a monorepo

Each backend deployment is a separate backend package with its own entrypoint and dependencies. For example:

~~~text
packages/
  app/
  backend-core/
    package.json
    src/index.ts
  backend-catalog/
    package.json
    src/index.ts
  backend-automation/
    package.json
    src/index.ts
~~~

Example Catalog backend:

~~~typescript
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-search-backend'));

backend.start();
~~~

Example Automation backend:

~~~typescript
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));

backend.start();
~~~

Each package installs only the dependencies needed for that backend. Modules extending a plugin must be registered in the same backend that hosts the target plugin. For example, a Catalog module must be placed in the backend containing the Catalog plugin.

Build and deploy each backend package as a separate artifact. With Docker, you can reuse Backstage's host build/backend bundle workflow, but you need an appropriate Dockerfile/build context for each package. Do not assume `packages/backend`'s Dockerfile will automatically build new backend packages.

## 16. DiscoveryService for backend-to-backend routing

When plugins in different backends need to call each other, they cannot use internal imports or assume all plugins live in the same process. They communicate over HTTP.

`DiscoveryService` provides URLs for other plugins:

- `getBaseUrl(pluginId)` returns the internal URL suitable for backend-to-backend communication.
- `getExternalBaseUrl(pluginId)` returns the URL accessible by the frontend or external systems.

In a split backend model, a custom discovery implementation or configuration is needed to map each plugin ID to the right backend service. For instance, requests to the `catalog` plugin must go to the Catalog backend instead of the Core backend.

Backstage provides `HostDiscovery` and `discovery.endpoints` configuration for certain URL overrides. In complex topologies, verify your project version's API and explicitly define internal/external endpoints for each plugin.

Do not cache discovery URLs too early if deployments can change endpoints. The Discovery API is designed to query the URL right before sending a request to support flexible routing.

## 17. Frontend-to-backend routing when the backend is split

Even when backend plugins know each other's URLs, the frontend still needs to know where requests for each plugin should go.

There are two common approaches:

1. **Reverse proxy/gateway:** the frontend calls a single common base URL; the proxy routes `/api/<pluginId>` to the backend owning that plugin.
2. **Custom DiscoveryApi:** the frontend queries a discovery implementation to get the base URL of the backend corresponding to the plugin ID.

Example routing via a reverse proxy:

~~~nginx
location /api/catalog/ {
  proxy_pass http://backstage-catalog-backend:7007/api/catalog/;
}

location /api/search/ {
  proxy_pass http://backstage-catalog-backend:7007/api/search/;
}

location /api/scaffolder/ {
  proxy_pass http://backstage-automation-backend:7007/api/scaffolder/;
}

location /api/ {
  proxy_pass http://backstage-core-backend:7007/api/;
}
~~~

This is an illustrative configuration. Check trailing slashes, path rewrites, request headers, streaming, timeouts, and WebSockets if plugins require them. All public routes must pass through the same designed authentication/TLS layer.

Backstage also documents a Gateway Backend plugin in current docs to centralize frontend request routing in a gateway deployment. If choosing this approach, verify supported packages and APIs in your exact Backstage release. A gateway does not replace configuring `DiscoveryService` for internal calls.

## 18. Plugin communication over HTTP and service-to-service auth

Backstage plugins have independent runtime boundaries. When a plugin needs data from another plugin, use API/network calls according to the published contract.

In a split backend:

- Keep the backend's default authentication policy enabled.
- Use Backstage's service-to-service authentication for inter-plugin requests.
- Configure internal service URLs to be reachable only on the private network.
- Do not use a single broad-privilege static token shared across all backends.
- Ensure the reverse proxy/gateway does not strip the `Authorization` header or misroute requests.
- Set timeouts, retries, and idempotency for inter-backend calls.
- Propagate request IDs/trace context to investigate requests across multiple deployments.

Splitting backends does not eliminate the need for authorization. The receiving backend must still validate credentials and permissions for the requested action/resource.

## 19. Databases and data when splitting backends

Each plugin has its own logical database scoped by plugin. Multiple plugins can usually share a single PostgreSQL DBMS instance, but they should not directly access another plugin's tables.

When splitting backends:

- Use an external database service with appropriate availability.
- Keep plugin database names/prefixes consistent across replicas of the same plugin.
- Do not let each replica create its own unshared database.
- Manage migrations alongside the release of the plugin/backend that owns the schema.
- Define migration ordering when deploying multiple backends.
- Size connection pools based on total replicas to avoid exceeding DB limits.
- Back up databases and test restores independently of backend containers.

If two backend packages install the same plugin ID in the same deployment environment, check how plugin databases and schemas are configured to prevent two codebases from managing the same schema with incompatible versions.

## 20. TechDocs as an example of workload and artifact separation

TechDocs illustrates another type of separation: decoupling documentation building from the request-time backend.

In small environments, TechDocs can build docs and serve files with its basic configuration. For production, Backstage recommends that CI/CD build docs from repositories and publish static files to cloud object storage, while `techdocs-backend` only reads artifacts to serve the TechDocs Reader.

~~~mermaid
flowchart LR
  Repo["Docs in Git repository"]
  CI["CI/CD build TechDocs"]
  Storage[("S3 / GCS / Azure Blob")]
  Backend["techdocs-backend"]
  Reader["TechDocs Reader"]
  Repo --> CI --> Storage
  Reader --> Backend --> Storage
~~~

Storage permissions:

- The CI pipeline needs write access to publish docs.
- `techdocs-backend` only needs read access to serve docs.
- Browsers should not be granted direct read access to object storage if the docs are not public.
- Responses from storage can be cached if latency is high.

This separates the build workload from the read path; you do not have to split the entire Backstage backend just to use TechDocs.

## 21. Building a Docker image for the backend

Backstage provides a sample Dockerfile in `packages/backend/Dockerfile`. The official guide recommends a host build because it is faster and caches more efficiently in many cases.

Typical workflow from the repository root:

~~~bash
yarn install --immutable
yarn tsc
yarn build:backend
docker image build . -f packages/backend/Dockerfile --tag backstage:1.0.0
~~~

The build context must be the repository root so Docker can access the root `package.json`, `yarn.lock`, `.yarn`, and required packages.

The Node version used during the build must match the Dockerfile's Node base image. Native modules may fail at runtime if the two environments use incompatible Node versions.

If the backend is split into multiple packages, each package needs a corresponding backend bundle and image artifact. You can reuse a common build process via package parameters, a Dockerfile template, or an internal build pipeline, but you must verify that the final bundle contains only the required plugins/modules.

## 22. Kubernetes Service and Ingress

In Kubernetes, a Deployment manages pod replicas; a Service provides a stable address inside the cluster; an Ingress or load balancer receives external traffic.

Example internal Service for the backend:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: backstage-backend
  namespace: backstage
spec:
  type: ClusterIP
  selector:
    app: backstage
  ports:
    - name: http
      port: 7007
      targetPort: 7007
~~~

Example same-origin Ingress route when the backend serves the frontend as well:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: backstage
  namespace: backstage
spec:
  rules:
    - host: portal.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: backstage-backend
                port:
                  number: 7007
~~~

When the static frontend is separated, create a Service for NGINX/static hosting and route the frontend to that Service; route `/api` to the backend Service. When the backend is split, route `/api/catalog`, `/api/search`, and `/api/scaffolder` to the respective backend Services.

The manifests above are skeletons for understanding routing, not complete production manifests. Add TLS, secrets, resource limits, security contexts, probes, NetworkPolicies, autoscaling, and policies for your ingress controller.

## 23. Security and network boundaries for each model

| Zone | Requirements |
| --- | --- |
| Browser-facing frontend | HTTPS, CSP, public config without secrets |
| Ingress/gateway | TLS, route allowlist, header forwarding, and access logging |
| Backend Service | Private network; accept traffic only from ingress/gateway and authorized backends |
| Backend-to-backend | Service authentication, authorization, timeouts, and tracing |
| PostgreSQL | Not public; dedicated credentials and backups |
| Cache/search | Private network, authentication, and restricted access |
| Object storage | CI write, backend read; browser access only if docs are allowed to be public |
| Container image | Pin version/digest, vulnerability scanning, run non-root when appropriate |

A multi-backend topology is not automatically more secure. If every service is publicly exposed or shares the same credentials, security boundaries remain weak. Splitting the backend only provides security benefits when paired with appropriate network policies, permissions, and separate credentials.

Do not enable the Guest auth provider in production. Do not expose backend ports, databases, or internal services directly to the Internet just for frontend access; route through a controlled ingress/gateway.

## 24. Process for choosing a topology from operational signals

| Scenario | Option to evaluate first |
| --- | --- |
| New portal, low load, small ops team | Backend serving frontend |
| Slow static page loads due to frontend asset traffic | Split frontend to CDN/static host |
| Slow backend APIs without a single plugin bottleneck | Horizontally scale the same backend |
| Heavy Catalog processing impacting Scaffolder | Split Catalog/Search backend after measuring load |
| Scaffolder tasks have distinct queues and resource profiles | Split Automation backend |
| Need credential/network isolation per workload | Split backend along trust boundaries |
| Heavy TechDocs builds | Move builds to CI and publish to object storage |
| Lacking metrics or tracing | Keep topology simple and add observability first |

Do not split the backend just to mimic microservices. Every new deployment adds routing, release, alerting, ownership, and incident response overhead. Split when you have a measurable goal such as reducing latency, isolating workloads, improving availability, or restricting access permissions.

## 25. Migration path from a single backend to a split topology

A safe transition can follow these steps:

1. **Measure baseline:** record API latency, CPU/memory, Catalog processing duration, Scaffolder queue, and frontend load time.
2. **Select workload:** identify which plugin needs separate scaling/isolation and why.
3. **Create new backend package:** register only the plugins/modules belonging to that workload; clean up unused dependencies in the old backend.
4. **Prepare database:** use stable plugin-scoped databases, check migrations, and verify connection permissions.
5. **Configure discovery:** map plugin IDs to the correct internal/external URLs.
6. **Configure routing:** ingress/gateway routes frontend requests; backend discovery handles internal calls.
7. **Verify auth:** check service-to-service auth, user identity, permissions, and webhook callbacks.
8. **Test deployment:** run the new backend with limited traffic or in a staging environment.
9. **Shift traffic:** switch routes for the split plugin and monitor errors/latency.
10. **Rollback:** keep the old image, routes, and config ready to revert if migrations or integrations fail.

Avoid changing database schemas and switching routes at the same time without a compatibility plan. Prefer expand/contract migrations so old and new versions can coexist during the rollout.

## 26. Troubleshooting deployment issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Frontend returns 404 after splitting | Static host missing SPA fallback | Fall back routes to `index.html` |
| API returns 404 through ingress | Wrong route prefix or path rewrite | Check `/api/<pluginId>` and trailing slash |
| Frontend loads but APIs fail | Wrong `backend.baseUrl` or proxy route | Check public URL and API routes |
| Frontend config unchanged after deploy | Static bundle baked config from previous build | Rebuild bundle with correct frontend config |
| Secret appears in bundle | Backend-only config placed in frontend | Remove secret, rotate credential, and move to backend secret |
| Catalog backend not called | `DiscoveryService` maps plugin ID incorrectly | Check catalog URL and internal/external routing |
| Plugin A calling Plugin B returns 401 | Wrong service-to-service auth or proxy header | Check credentials, auth policy, and headers |
| Backend split but frontend cannot find API | Missing custom `DiscoveryApi` or gateway routing | Configure frontend discovery or reverse proxy/gateway |
| Backend replicas have different data | Local SQLite/file or memory used as state | Move state to external DB/shared storage |
| Adding replicas overloads DB | Connection pool multiplied by replicas | Calculate total connections and adjust pool/DB capacity |
| Catalog processing does not improve | Bottleneck is in DB or upstream | Measure queries, provider latency, and processing duration |
| App Backend does not serve expected page | App router registered before API routers or route conflict | Register App Backend last and check routes |
| TechDocs fails after splitting backend | Wrong storage permissions or object path | Check backend read, CI write, and TechDocs metadata |
| Split backend image missing plugin | Incorrect package dependencies or bundle build | Check package entrypoint, dependencies, and bundle contents |
| Rolling update causes request errors | API/schema incompatible between two versions | Use expand/contract and controlled rollouts |

## 27. Hands-on exercise: choosing a topology for DEVOPS_BACKSTAGE

### Scenario

DEVOPS_BACKSTAGE integrates Software Catalog, Software Templates, TechDocs, Search, and multiple DevOps providers. Initially, the portal runs a single backend serving the frontend as well. As the number of Components and template executions grows, Catalog processing begins consuming significant backend resources.

### Step 1 — Start with the simple model

- Package frontend and backend in a single image.
- Register App Backend after the API plugins.
- Use an external PostgreSQL database.
- Place the backend behind ingress and enable HTTPS/production auth providers.
- Collect metrics for Catalog, Scaffolder, and API latency.

### Step 2 — Scale horizontally first

- Run two or three identical backend replicas.
- Share PostgreSQL.
- Configure shared cache/search services if plugins need them.
- Verify scheduled tasks, Catalog processing, and Scaffolder tasks do not run unintended duplicates.
- Compare latency and resource utilization before/after.

### Step 3 — Evaluate splitting Catalog

If Catalog continues to impact Scaffolder:

- Create `packages/backend-catalog`.
- Install only Catalog and Search plugins/modules.
- Build/deploy a separate image.
- Place the Catalog backend behind a private Service.
- Configure `DiscoveryService` so other plugins can locate the Catalog backend.
- Configure ingress/gateway so the frontend routes `/api/catalog` and `/api/search` to the new backend.

### Step 4 — Consider a separate static frontend

If frontend asset traffic grows:

- Remove App Backend from the backend package.
- Build `packages/app` into a static bundle.
- Deploy the bundle to a CDN or NGINX.
- Route `/api/*` through the gateway to the appropriate backend.
- Build the frontend with public config for the target environment.
- Verify auth callbacks, SPA fallback, and cache headers.

### Step 5 — Test the new topology

| Test | Expected result |
| --- | --- |
| Browser opens portal root | Frontend loads |
| Browser opens entity URL directly | Static host returns `index.html` |
| Frontend calls Catalog API | Gateway routes to Catalog backend |
| Scaffolder calls Catalog if needed | Backend discovery locates the right endpoint |
| Service-to-service request | Authentication succeeds |
| User lacks permission | Backend returns 403 |
| Restart one backend replica | Load balancer routes requests to available replicas |
| Catalog backend restarts | Core backend and frontend continue operating per designed dependency level |
| Database migration | Schema is compatible with rollout |
| Frontend bundle rebuilt | Public config matches environment, no secrets present |

### Completion criteria

- Deployment model is selected based on load and operational requirements.
- Frontend/API traffic paths are illustrated in a diagram.
- App Backend is enabled/disabled appropriately for the model.
- Database/cache/search are properly shared across replicas.
- Split backends have appropriate `DiscoveryService` and frontend routing.
- Network/auth boundaries are verified.
- Rollout and rollback plans exist.
- Metrics confirm the new topology improves the original issue.

## 28. Checklist before finalizing production topology

- [ ] Distinguished frontend app, backend instance, plugins, and external services.
- [ ] Documented the rationale for choosing backend-serving-frontend vs. separate static frontend.
- [ ] Evaluated horizontal scaling before splitting the backend.
- [ ] Measured Catalog processing, Scaffolder queue, API latency, and frontend load.
- [ ] If using App Backend, registered the plugin after API routes.
- [ ] If separating the frontend, removed App Backend and app dependency from the backend.
- [ ] Frontend config is built for the right environment and contains no secrets.
- [ ] Static host supports SPA fallback and appropriate cache headers.
- [ ] API routes and frontend routes share the same origin or CORS is explicitly configured.
- [ ] Backend replicas use an external database and required shared state.
- [ ] Local SQLite or local files are not used as shared state for replicas.
- [ ] Each split backend installs only the necessary plugins/modules.
- [ ] `DiscoveryService` maps internal/external URLs correctly per plugin ID.
- [ ] Frontend `DiscoveryApi` or gateway/reverse proxy routes properly.
- [ ] Service-to-service authentication and permissions remain active.
- [ ] Database migrations are compatible during rolling deployments.
- [ ] Connection pools are sized for total replicas.
- [ ] Docker images are built from the right commit and compatible Node version.
- [ ] Kubernetes Services expose backends only on the private network.
- [ ] Ingress has appropriate TLS, routes, and timeouts.
- [ ] Secrets are sourced from a secret manager or Kubernetes Secrets.
- [ ] TechDocs artifacts use appropriate storage when scaling.
- [ ] Monitoring, logs, traces, and alerts exist per plugin/workload.
- [ ] Rollout/rollback plans and post-deploy smoke tests are in place.
- [ ] Owners are assigned for each backend deployment and API contract.

## References

- [Backstage — Scaling your deployment](https://backstage.io/docs/golden-path/deployment/scaling/): horizontal scaling, separate frontend, and split backend.
- [Backstage — Building a Docker image](https://backstage.io/docs/deployment/docker/): host build, multi-stage build, and separate frontend/backend images.
- [Backstage — Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/): Deployment, Service, database, Secret, and Ingress.
- [Backstage — Building Backends](https://backstage.io/docs/backend-system/building-backends/): multiple backend packages, DiscoveryService, and split backend routing.
- [Backstage — Backend Architecture](https://backstage.io/docs/next/backend-system/architecture/): backend instance, plugin isolation, and service communication.
- [Backstage API — DiscoveryService](https://backstage.io/api/next/interfaces/_backstage_backend-plugin-api.index.DiscoveryService.html): internal and external plugin endpoint discovery.
- [Backstage API — DiscoveryApi](https://backstage.io/api/stable/types/_backstage_frontend-plugin-api.index.DiscoveryApi.html): frontend plugin backend URL discovery.
- [Backstage — Gateway Backend Plugin](https://backstage.io/api/next/modules/_backstage_plugin-gateway-backend.html): gateway routing for distributed backend deployments.
- [Backstage — Build System](https://backstage.io/docs/tooling/cli/build-system/): frontend static bundle, backend bundle, and package roles.
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/): CI-generated docs, cloud storage, and TechDocs backend read path.

> **Version note:** Examples use the New Backend System and Backstage CLI package roles. Discovery configuration, gateway plugin, Dockerfile, and package scripts may change across releases. Verify your application's exact Backstage version, dependency graph, and config schema before deploying.
