# Diagnosing Plugin Errors Caused by Annotations, Endpoints, or Version Mismatches

## 1. Objectives and Approach

In the **DEVOPS_BACKSTAGE** module, learners build a developer portal with Backstage, combining the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience. The portal can also integrate plugins for source control, CI/CD, Kubernetes, cloud, observability, and internal systems.

A plugin displaying errors can stem from multiple layers: an entity missing an annotation, the Catalog failing to process the entity, the frontend lacking an extension registration, the backend plugin failing installation or initialization, a wrong endpoint, insufficient permissions, TLS/CORS/DNS errors, or incompatible package/plugin versions. UI symptoms often look identical even though fixes differ completely.

This lesson provides a repeatable diagnostic workflow:

1. Pinpoint the exact plugin, entity, route, environment, and error timestamp.
2. Classify the failure under Catalog metadata, frontend, backend, network, authentication/authorization, or dependency versions.
3. Verify annotations follow the right schema on the right entity.
4. Verify the plugin is registered on both frontend and backend.
5. Verify the endpoint from the exact location executing the request.
6. Check credentials, permissions, TLS, proxies, and CORS.
7. Cross-check package versions and backend architecture.
8. Create a minimal reproduction, fix one cause at a time, and verify.
9. Document evidence, recovery steps, and recurrence prevention.

After this lesson, learners can distinguish annotation errors from endpoint or version mismatch errors; read Catalog processing statuses and browser network traffic; identify whether requests originate from the browser or backend; analyze package trees and API compatibility; and build a plugin troubleshooting runbook.

## 2. Request Architecture of a Backstage Plugin

### 2.1. Core Layers

A plugin may consist of:

- Frontend extension: route, entity page tab, card, sidebar item, or component.
- Frontend API client: calls the backend plugin or proxy.
- Backend plugin: handles requests, authentication, authorization, and downstream calls.
- Configuration schema: defines endpoints, credentials, features, and behavior.
- Catalog integration: reads entity metadata and annotations.
- External system: Git provider, Kubernetes API, CI server, TechDocs storage, or internal API.

Not every plugin uses all layers. A simple frontend plugin may only render existing data; system-integration plugins usually require a backend to hold credentials and control outbound requests.

### 2.2. Flow Diagram

~~~mermaid
flowchart LR
    User["Developer browser"] --> UI["Backstage frontend"]
    UI --> Entity["Catalog entity context"]
    UI --> API["Plugin API client"]
    API --> Backend["Backstage backend plugin / proxy"]
    Backend --> Config["Backend configuration"]
    Backend --> Auth["Identity and authorization"]
    Backend --> External["External endpoint"]
    External --> Backend
    Backend --> API
    API --> UI
    Entity --> Annotation["Entity annotations"]
    Annotation --> API
~~~

### 2.3. Identify Where Requests Execute

This is a crucial step:

- Requests from the browser are governed by browser networking, CORS, cookies, and public DNS.
- Requests from the Backstage backend are governed by backend DNS, egress firewalls, proxies, TLS trust stores, and service credentials.
- Requests from the Kubernetes plugin backend require permissions to the Kubernetes API and target resources.
- Requests from the TechDocs generator may run in a CI/build environment, whereas readers run in portal/backend/storage.

A URL opening on a laptop does not prove the backend container can reach it. Conversely, the backend reaching an API does not prove browsers can call that API directly.

### 2.4. Symptoms Do Not Point to a Single Cause

For example:

- An empty card may mean a missing annotation, an unprocessed entity, an unmounted frontend extension, or an empty backend response.
- HTTP 404 may mean a wrong path, unregistered route, bad reverse proxy rewrite, or unstarted backend plugin.
- HTTP 401/403 usually involves identity, tokens, or permissions, yet can also mean a proxy stripped headers.
- HTTP 500 may come from plugin bugs, config parsing, dependencies, or downstream errors.
- TypeScript compile errors may stem from changed API imports across versions or skewed packages.
- A plugin rendering without data may mean annotations mismatch resource labels or identity filters.

Do not change annotations just because a card is blank. First find which request fails and which layer returns the error.

## 3. Start with a Compact Incident Record

Before altering configuration, record:

| Field | Details to Record |
|---|---|
| Plugin | Package name and failing feature |
| Entity | Kind, namespace, name, and entity reference |
| Environment | Local, dev, staging, or production |
| Version | Backstage app and plugin package versions |
| Symptom | Blank card, 404, 401, 403, 5xx, build error |
| Time | Timestamp and timezone |
| Request | Method, path, status, and request ID if present |
| Scope | One entity, one plugin, one cluster, or entire portal |
| Last change | Most recent commit, config, annotation, endpoint, or upgrade |

Never put tokens, cookies, `Authorization` headers, or sensitive payloads into incident records.

### 3.1. Scope the Impact

- Single entity fails: prioritize checking metadata, annotations, owner, and resource mappings.
- All entities for one plugin fail: check backend plugin, config, endpoint, permissions, and version.
- Single environment fails: compare environment config, DNS, certificates, secret injection, and network policies.
- Multiple plugins fail together after deploy: check backend startup, shared proxies, identity provider, and package upgrades.
- Only build/compile fails: check package compatibility and lockfile before investigating runtime endpoints.

### 3.2. Capture Pre-Change State

Preserve:

- Catalog entity YAML.
- Catalog processing status.
- Redacted frontend browser console and network requests.
- Relevant backend logs.
- Relevant config keys excluding secrets.
- Package versions and lockfile diffs.
- Deployment revision.
- Endpoint health from the actual runtime network.

Do not change multiple variables at once; if annotation, endpoint, and package all change together, you lose clarity on which edit solved the bug.

## 4. Check the Software Catalog Entity First

### 4.1. Verify Entity Reference

An entity reference follows `namespace/kind/name` (or `kind:namespace/name`). For example:

~~~text
component:default/payments-api
~~~

Check:

- Is `kind` right: `Component`, `API`, `System`, `Resource`, `Group`, etc.?
- Is `namespace` right: `default` or configured namespace?
- Does `name` match the entity opened in the plugin?
- Does the entity exist and process cleanly in the Catalog?
- Is the plugin reading the right entity context rather than a different entity?

Do not confuse display name with entity name. Display names can change, while entity references used for linking must stay stable.

### 4.2. Check Catalog Processing Status

Open the Catalog entity page or Catalog API/UI provided in the lab. Check:

- Was the entity ingested from a location?
- Does YAML parse cleanly?
- Are kind/spec valid?
- Are annotations saved in entity metadata?
- Do relations contain unresolved references?
- Do processors report warnings/errors?
- Is the entity orphaned or dropped from the catalog?

If the Catalog failed to ingest the entity, plugins cannot read annotations from it. Fixing the plugin before fixing ingestion targets the wrong layer.

### 4.3. Example Component Descriptor

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing API for the commerce system
  annotations:
    github.com/project-slug: example-org/payments-api
    backstage.io/techdocs-ref: dir:.
    backstage.io/kubernetes-id: payments-api
  tags:
    - payments
    - backend
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-engineering
  system: commerce
~~~

The example includes three annotations for three separate integrations. A plugin reads only the annotations it supports; adding an annotation does not automatically install or enable a plugin.

### 4.4. Metadata vs. Annotations

- `metadata.name`: entity identifier.
- `metadata.namespace`: entity namespace.
- `metadata.annotations`: key/value pairs for integrations and tooling.
- `metadata.labels`: Catalog entity classification.
- `spec.owner`: accountable owner.
- `spec.system`: system containing the component.
- `spec.type`/`lifecycle`: component type and lifecycle stage.

Never put owner inside annotations if the schema requires `spec.owner`. Never use Catalog labels instead of plugin annotations if the plugin looks strictly in `metadata.annotations`.

### 4.5. Keys and Values Must Match Exactly

Annotation keys must match exact spelling, dots, hyphens, and namespaces. Values must fit the format expected by the plugin.

Examples:

- `github.com/project-slug` normally follows `organization/repository`.
- `backstage.io/techdocs-ref` must point to the doc source per TechDocs conventions.
- `backstage.io/kubernetes-id` must match labels on workloads searched by the plugin.

Do not invent keys like `backstage.io/github-repo` or `backstage.io/k8s-id` expecting the plugin to understand them. Consult documentation for the exact plugin/version installed.

### 4.6. Annotations Placed on the Wrong Entity

Some plugins read annotations on `Component`; others may read from `API` or other entities depending on the plugin. Placing an annotation on `Group` or `System` does not ensure a Component page receives that value.

Check plugin documentation for:

- Supported entity kinds.
- Read annotation keys.
- Whether inheritance from System/Group exists.
- Which entity page extensions consume the annotation.
- Whether additional labels/namespaces are required alongside it.

Never assume metadata inherits automatically across owner or system relations.

## 5. Distinguish Annotation Errors from Plugin Registration Errors

### 5.1. Verify Frontend Plugin Registration

Having a package in `dependencies` does not mean it renders. The app must register routes, extensions, or entity tabs per that version's API.

Check:

- Frontend package appears in the package manifest.
- Plugin is imported in `App.tsx` or extension registry.
- Route path is mounted.
- Entity page includes the corresponding extension.
- Component renders for the right entity kind.
- Feature/permission policies do not hide the extension.
- Browser bundle loads the plugin chunk.

### 5.2. Verify Backend Plugin Initialization

If the plugin needs a backend:

- Backend package is installed.
- Backend entry point registers the plugin.
- Backend logs record successful plugin startup.
- Config schema loads properly.
- Routes are mounted.
- Dependency injection/service registrations succeed.
- Plugin did not crash during startup.

### 5.3. Two Common Backend Architectures

Backstage codebases may use the legacy backend architecture or the new backend system. Different plugin versions provide different entry points and registration patterns.

- Legacy backends initialize routers/plugins and mount them into the backend app via legacy conventions.
- The new backend system uses backend features/plugin registrations and corresponding service APIs.

Never mix example snippets from both architectures without following the migration guide. If a new backend package only exports a feature for the new backend system while the app uses legacy registration, the plugin may fail to initialize or fail to compile.

### 5.4. Indicators of Unregistered Routes

- Frontend calls an endpoint and receives 404 from the Backstage backend.
- Backend logs show no startup record for the plugin.
- API route is absent from the backend route tree/logs.
- Package exists in lockfile, yet backend entry does not import/register it.
- Plugin works locally on one branch, yet is absent from the deployed artifact.

A 404 from the backend does not automatically prove a downstream endpoint is wrong. Determine whether the 404 came from a Backstage route or an external API using response bodies, server logs, and request correlation.

## 6. Diagnosing Annotations for Git Provider Plugins

### 6.1. GitHub Repository Annotation

A common annotation linking a Component to a GitHub repository:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: example-org/payments-api
~~~

Check:

- Key is exact `github.com/project-slug`.
- Value uses `organization/repository`, not a full clone URL if the plugin expects a slug.
- Repository exists.
- GitHub integration host matches the repository host.
- Catalog entity refreshed/processed after changes.
- Plugin entity card/page is registered.

### 6.2. Git Integration Config

Backend integrations need matching hosts and appropriately scoped credentials. Conceptual example:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Tokens must be injected from a secret store or runtime environment. Never commit real values.

If the repository lives on GitHub Enterprise, host and base URL must match the Enterprise hostname. Never use a `github.com` token for an Enterprise host unless your organization configured it accordingly.

### 6.3. Check Permissions and Repository Visibility

- Does the token have read access to the repository?
- Is the repository private or public?
- Is the App identity installed on the organization/repository?
- Does organization policy block the app/token?
- Do branches or metadata endpoints require distinct permissions?
- Does the backend runtime receive the secret?

401/403 from a Git provider usually warrants inspecting token scopes, app installations, SSO authorization, and repository access. Never resolve it by granting admin scopes to the token.

### 6.4. Distinguish Catalog Provider from Entity Annotation

The GitHub Catalog provider ingests entities from repositories/organizations. The GitHub entity plugin uses annotations to display repository details on entity pages. One ingests metadata; the other reads metadata to render integrations.

If the entity is missing, check the provider/location. If the entity appears yet the GitHub card is blank, check annotations, frontend extensions, backend integrations, and permissions.

## 7. Diagnosing Kubernetes Plugin Annotations and Connectivity

### 7.1. Component Annotation

Example Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  annotations:
    backstage.io/kubernetes-id: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-engineering
~~~

The plugin uses this annotation to match the entity with workloads carrying matching labels. Annotation names must match your plugin version and current configuration.

### 7.2. Labels on Kubernetes Workloads

Deployment/Pod templates need labels matching the ID:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
        backstage.io/kubernetes-id: payments-api
    spec:
      containers:
        - name: app
          image: example.invalid/payments-api:lab
~~~

A frequent mistake is setting the Catalog annotation to `payments-api` while Pod labels read `payments`, or putting the label only on Deployment metadata rather than the Pod template. Plugins typically query workload resources by label; verify the exact objects the plugin looks up.

### 7.3. Namespace and Cluster Scope

If workloads run in namespace `commerce`, the plugin must be configured to look in the right namespace or use supported annotations/selectors.

Check:

- Namespace exists.
- Cluster is registered in Backstage config.
- Cluster name/locator matches.
- Plugin has list/get permissions for resources in that namespace.
- Entity carries a namespace annotation if required by plugin/version.
- Label selectors do not exclude Pods.
- Resources are not running on a different cluster than the one queried.

Do not invent arbitrary cluster annotations. Use only keys supported by your plugin/version.

### 7.4. Illustrative Kubernetes Backend Config

The config below illustrates declaring a cluster in the Backstage backend. Verify keys and auth providers against your installed Kubernetes plugin version:

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: multiTenant
  clusterLocatorMethods:
    - type: config
      clusters:
        - name: dev-cluster
          url: https://kubernetes-api.example.invalid
          authProvider: serviceAccount
          serviceAccountToken: ${K8S_SERVICE_ACCOUNT_TOKEN}
          skipTLSVerify: false
~~~

Never enable `skipTLSVerify` in real environments. CA trust and tokens must be injected securely. Some versions/plugins use different auth or cluster locator schemas; do not copy this snippet if your package's config schema rejects it.

### 7.5. RBAC for the Kubernetes API

The Backstage backend needs read permissions on exact resource types. Example read-only Role in a lab namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: backstage-kubernetes-reader
  namespace: commerce
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "configmaps", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
~~~

This Role is only an example matching what the plugin needs. Grant least privilege; avoid granting `secrets` or write verbs if the plugin only displays workloads. ServiceAccount bindings must point to the exact namespace and identity used by the backend.

### 7.6. Verify Connectivity and Permissions

From the exact backend identity/context, confirm:

- API server DNS resolves.
- TLS certificate is trusted.
- Token is unexpired.
- RoleBinding/ClusterRoleBinding targets the right ServiceAccount.
- Required list/get permissions exist on target resources.
- Network egress from backend to API server is permitted.
- Plugin selects the right cluster and namespace.

Running `kubectl` checks is meaningful only if tested under an identity equivalent to the backend. A developer's laptop permissions do not prove the Backstage ServiceAccount has access.

## 8. Diagnosing TechDocs Annotations and Endpoints

### 8.1. Documentation Source Annotation

Example:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

The value must align with doc source locations and your organization's TechDocs builder/publisher setup. If docs live in another repository or subdirectory, use a supported ref convention rather than assuming `dir:.` always works.

### 8.2. Check Build and Publish Independently

TechDocs spans several stages:

1. Read annotation and resolve source location.
2. Generator builds site from Markdown/MkDocs.
3. Publisher saves site artifacts.
4. Backend/reader retrieves artifacts.
5. Frontend renders documentation pages.

If builds fail, inspect generator logs. If builds pass yet the portal shows nothing, inspect publisher, storage, backend URL, and reader. If pages render with broken assets, inspect base paths and static asset URLs.

### 8.3. Storage Endpoints

Verify:

- Storage bucket/path is right.
- Backend holds read permissions.
- Publisher holds write permissions.
- Public/private URLs match architecture.
- Network egress/ingress is allowed.
- Object keys match entity namespace/kind/name.
- Caches are not serving stale artifacts post-publish.

Do not grant storage write permissions to all portal users if only the pipeline needs to publish.

## 9. Endpoints and Proxies: Verify from the Exact Runtime

### 9.1. Distinguish Base URLs

Backstage typically tracks key URLs:

- `app.baseUrl`: URL browsers use to open the frontend.
- `backend.baseUrl`: URL browsers or clients use to reach the backend.
- `backend.listen.port`: port the backend process binds.
- Plugin-specific endpoints: downstream system URLs.
- Proxy targets: endpoints called by the backend on behalf of the browser.

Wrong base URLs can send requests to `localhost`, unresolvable internal hostnames, or broken paths behind reverse proxies.

### 9.2. Inspect Browser Network

In Developer Tools:

- Identify the request URL.
- Check method and status.
- Inspect sanitized response bodies.
- Check initiator to see which plugin/component fired the request.
- Inspect request timing and redirects.
- Check `OPTIONS` preflight if CORS applies.
- Capture request IDs/correlation IDs.
- Compare working vs. failing requests.

Never share unredacted HAR files, as they may expose cookies, tokens, query data, or sensitive response payloads.

### 9.3. Inspect Backend Outbound Traffic

From backend logs or runtime environment, check:

- DNS resolution.
- TCP connectivity.
- TLS handshake and CA chains.
- Proxy environment settings.
- Firewalls/security groups/network policies.
- Service credentials.
- Endpoint paths and API versions.
- Timeouts and retries.
- Downstream status/body.

Never use the browser to test an endpoint on behalf of the backend if the backend actually makes the request.

### 9.4. Path Prefixes and Reverse Proxies

When the portal is served under a path prefix such as `/backstage`, reverse proxies must rewrite and forward frontend/backend paths accurately. Stripping the prefix or doubling it causes plugin APIs to return 404.

Check:

- `app.baseUrl` has the right scheme/host/path.
- `backend.baseUrl` has the right public path.
- Reverse proxy routes to backend.
- `X-Forwarded-Proto`/`Host`/`Prefix` headers if used.
- Redirect `Location` headers.
- WebSocket or streaming routes if needed by plugins.
- Health endpoint paths.

Never hardcode `localhost` URLs in production configuration.

### 9.5. CORS

CORS applies solely to cross-origin browser requests. If a plugin calls an external API directly from the browser, the browser may block it even when `curl` succeeds.

Prefer backend proxies when holding credentials or hiding secrets. If browsers must call directly, allowlist specific origins, methods, and headers. Never combine wildcard origins with credentialed requests.

### 9.6. Illustrative Proxy Config

Conceptual example of a proxy endpoint in Backstage:

~~~yaml
proxy:
  endpoints:
    /payments-api:
      target: https://payments.example.invalid
      changeOrigin: true
      headers:
        Authorization: Bearer ${PAYMENTS_API_TOKEN}
~~~

Proxy syntax and credential attachment vary by Backstage version. Check config schemas and plugin APIs. Tokens must be injected from a secret store, never committed to Git. Proxy only to approved endpoints with timeouts and egress controls.

## 10. Authentication and Authorization on Plugin Calls

### 10.1. Distinguish 401 and 403

- 401 typically means missing or invalid credentials.
- 403 typically means recognized identity lacking permission for the action/resource.
- Proxies or external systems may return different status codes; inspect response bodies and server logs before concluding.

### 10.2. Check Tokens

- Token is injected into the right backend process.
- Token is unexpired.
- Issuer/audience match if OIDC/JWT.
- Scopes/roles suffice for the API.
- Token matches the environment.
- Token is not revoked.
- No trailing newlines/whitespace corrupt headers.
- Credentials are not logged.

### 10.3. User Identity vs. Service Identity

Portal users may sign in cleanly while backend plugins still need dedicated service credentials to call Git/Kubernetes/CI. Conversely, a service token with repository read access does not imply every user may view all data.

Verify:

- Backstage user identity.
- Backstage permission policy.
- Backend service credentials.
- Downstream authorization.
- Entity visibility or ownership policies.

### 10.4. Do Not Fix Errors by Over-Granting Permissions

If a plugin hits 403:

1. Identify endpoint and method.
2. Identify the actual service identity.
3. Read the permission error.
4. Identify the missing resource/action permission.
5. Grant minimal required access.
6. Retest using the same identity.
7. Document scope and owner.

Never grant `cluster-admin`, organization admin, or full repository access just to "see if the error goes away."

## 11. TLS, DNS, and Networking

### 11.1. TLS Certificates

The backend may reject endpoints when:

- Certificates expire.
- Hostnames mismatch SANs.
- CAs are untrusted.
- Intermediate certificates are missing from the chain.
- TLS-inspecting proxies swap certificates.
- Container trust stores differ from local machines.

Never disable TLS verification as a long-term fix. Install the right CA chain or fix the endpoint certificate.

### 11.2. DNS

DNS resolution can differ across:

- Developer laptops.
- Backstage backend containers.
- Kubernetes Pods.
- CI runners.
- VPN networks.
- Production VPCs.

Run lookups from the environment executing the request. Inspect search domains, split-horizon DNS, private zones, and DNS policies.

### 11.3. Network Egress

Backend outbound traffic may be blocked by:

- Kubernetes `NetworkPolicy`.
- Cloud firewalls/security groups.
- NAT gateways.
- Egress proxies.
- Corporate proxies.
- Service mesh egress policies.

Verify destination host/port and allowlists. Do not open unrestricted internet egress when only one API is needed.

### 11.4. Timeouts and Retries

A plugin can error due to a slow downstream. Check:

- DNS/connect/TLS timings.
- Server response times.
- Browser, proxy, and backend timeouts.
- Retry counts.
- Circuit breakers.
- Rate limits.
- Request concurrency.

Unbounded retries or excessive timeouts can exhaust backend connection pools. Apply bounded retries with backoff and proper idempotency.

## 12. Version Mismatches Between Backstage Core and Plugins

### 12.1. Package Groups to Reconcile

An application can span multiple package groups:

- Backstage core packages.
- Frontend plugins.
- Backend plugins.
- Plugin API packages.
- Catalog React/API packages.
- Scaffolder/TechDocs packages.
- Shared UI/component packages.
- Backend service APIs.

A plugin may compile against one API while requiring different peer dependencies at runtime. A new backend package may require the new backend system. Version mismatch is not just differing version numbers; inspect compatibility ranges, peer dependencies, and API generations.

### 12.2. Indicators of Version Mismatch

- Missing module exports.
- TypeScript reports incompatible types or symbols.
- Plugin import paths changed.
- Peer dependency warnings/errors.
- Duplicate package versions in the dependency tree.
- Backend plugin fails to initialize against current APIs.
- Frontend extensions fail to render due to differing extension APIs.
- Runtime errors on service/token/route contracts.
- Local builds pass while deployed artifacts use a different lockfile.

### 12.3. Inspect Package Manifests and Lockfiles

Record:

- Backstage release/base package versions.
- Plugin frontend version.
- Plugin backend version.
- Peer dependency requirements.
- Package manager and version.
- Lockfile revision.
- Node version.
- Build artifact commit.

Never inspect only `package.json`; the lockfile determines what is actually installed.

### 12.4. Dependency Inspection Commands

The commands below use Yarn; exact syntax varies between Yarn Classic/Berry and project scripts:

~~~bash
yarn why @backstage/core-plugin-api
yarn why @backstage/plugin-catalog-react
yarn why @backstage/backend-plugin-api
yarn backstage-cli versions:check
~~~

If the CLI lacks `versions:check`, run `yarn backstage-cli --help` and consult your active release guide. Never run bulk version-bump commands before understanding the dependency graph and compatibility.

### 12.5. Reconcile Peer Dependencies

For each plugin:

1. Inspect package metadata from the package manager cache or internal registry.
2. Check `peerDependencies`.
3. Compare against installed core packages.
4. Read release notes/migration guides.
5. Check whether the backend plugin requires the new backend system.
6. Check which extension API the frontend plugin expects.
7. Pick a compatible set of versions.
8. Update the lockfile.
9. Run typecheck, lint, tests, and build.
10. Test in local/staging before promotion.

Do not use `--force` or `--legacy-peer-deps` to mask an incompatible dependency graph without understanding the consequences.

### 12.6. Avoid Duplicate Package Instances

Installing multiple versions of shared Backstage packages can cause type identity mismatches, split context/API instances, or bloated bundles.

Inspect dependency trees to find duplicated packages. Upgrade/deduplicate using package manager tooling and re-verify peer dependencies afterward. Never delete lockfiles arbitrarily to "clean up," as that can shift unrelated dependencies.

## 13. Backend Architecture Mismatch

### 13.1. Legacy Backend vs. New Backend System

Plugins may offer different integration paths depending on backend architecture. Follow guides matching your app:

- Legacy backend registration requires compatible router/plugin entry points and APIs.
- The new backend system requires plugins exporting compatible backend features or adapters/migration paths.
- Some plugins split backend and frontend packages separately.
- Some plugins require extra service APIs or permission integrations.

Never copy import/registration snippets from blogs or examples for another version without verifying your installed packages.

### 13.2. Indicators

- Backend imports cannot find the plugin module.
- TypeScript reports incompatible plugin types.
- Backend starts, yet routes never mount.
- Plugin initializes, yet dependency services are missing.
- Config keys are rejected due to changed schemas.
- Legacy routers are called inside an app migrated to the new backend architecture.

### 13.3. Resolution

1. Identify the current backend architecture.
2. Identify the plugin version and integration guide.
3. Inspect package entry point exports.
4. Consult examples from the same release line if available.
5. Choose the compatible migration path or version.
6. Run backend build/typecheck.
7. Verify plugin startup and routes.
8. Smoke test endpoints.
9. Document architecture assumptions in the README.

## 14. Ordered Diagnostic Workflow

Proceed step by step, preserving evidence and avoiding simultaneous multi-layer changes.

### Step 1 — Verify the Exact Entity

- Confirm entity reference.
- Confirm Catalog entity exists.
- Check processing status.
- Check annotation keys/values.
- Confirm annotations reside on the right kind/entity.

If the entity is absent or unprocessed, fix Catalog source/location first.

### Step 2 — Confirm the Plugin Renders

- Check frontend package.
- Check route/entity extension registration.
- Check permissions/visibility.
- Check browser console.
- Confirm plugin component mounts.

If the extension does not mount, fix frontend registration/versions; endpoints are not the primary suspect yet.

### Step 3 — Identify the Request Path

- Does the browser call the backend or an external API?
- Does the request path include the right prefix?
- Did Backstage or downstream return the response?
- What are the status code and body?
- Which request ID correlates?

If no request fires, check frontend extensions and API clients. If a request fires, continue.

### Step 4 — Verify Backend Routes

- Is the backend plugin registered?
- Are routes mounted?
- Did backend startup log errors?
- Does the reverse proxy rewrite paths?
- Which backend architecture does the app run?

If routes return 404 from Backstage, check registration and paths before downstream endpoints.

### Step 5 — Verify Endpoints from the Actual Runtime

- DNS.
- TCP.
- TLS.
- Proxy/firewall.
- URL paths/API versions.
- Timeouts/rate limits.
- Downstream health.

If browsers call directly, inspect browser networking. If the backend calls, verify from the backend environment.

### Step 6 — Verify Identity and Permissions

- User identity.
- Backstage permissions.
- Service credentials.
- Token scopes/expiry.
- Downstream roles.
- Resource/namespace scopes.

Grant only required permissions.

### Step 7 — Inspect Packages/Versions

- `package.json`.
- Lockfile.
- Peer dependencies.
- Duplicate packages.
- Backend architecture.
- Migration guides.

Upgrade or downgrade only based on compatibility evidence.

### Step 8 — Fix and Verify

- Make the minimal change.
- Run validations.
- Rebuild/restart.
- Test the exact same entity and endpoint.
- Test another entity to avoid single-record fixes.
- Confirm logs show no remaining errors.
- Record commit, release, and outcomes.

## 15. Symptom and Diagnostic Direction Table

| Symptom | Common Causes | First Check |
|---|---|---|
| Entity page lacks plugin tab | Unregistered frontend extension or hidden by permissions | App routes/extensions and permissions |
| Card appears blank | Missing/wrong annotation or empty backend return | Entity metadata and API response |
| Catalog entity missing | Location/descriptor/processor error | Catalog processing status |
| 404 from Backstage API | Unmounted backend plugin route or wrong path prefix | Backend logs and browser request URL |
| 404 from downstream | Wrong endpoint path/API version | Backend outbound logs and external API |
| 401 | Missing, wrong audience/issuer, or expired token | Identity/service credentials |
| 403 | Missing permission or wrong scope | Backend identity and downstream policies |
| 5xx | Plugin exception, config, or downstream error | Redacted backend stack trace |
| CORS error | Disallowed cross-origin browser call | Browser preflight and CORS config |
| TLS error | Invalid CA/hostname/certificate | Backend trust store and endpoint certs |
| DNS error | Host fails to resolve in runtime | DNS from exact container/network |
| Kubernetes plugin sees no Pods | Annotation ID/namespace mismatches labels/cluster | Entity annotations, Pod labels, and cluster |
| GitHub card empty | `project-slug`, host integration, or token | Annotations and Git provider config |
| TechDocs fails to load | `ref`, generator, publisher, or storage | TechDocs build/publish/reader |
| Build fails to compile | API/export/type mismatch | Package versions and peer dependencies |
| Plugin startup failure | Backend registration/architecture mismatch | Backend entry point and startup logs |
| Fails only in staging | Config/secret/network differs from production | Environment diff |
| Plugin breaks post-upgrade | Package skew or changed config schema | Lockfile, release notes, and config check |

## 16. End-to-End Walkthrough: Kubernetes Plugin Sees No Workloads

### Scenario

The `payments-api` Component opens its Kubernetes tab, yet shows no Deployments or Pods. The Catalog entity exists and the portal frontend has no JavaScript errors.

### Investigation

1. Open entity YAML and confirm `backstage.io/kubernetes-id` is `payments-api`.
2. Open Deployment manifest and confirm Pod template label `backstage.io/kubernetes-id` is also `payments-api`.
3. Confirm Pod template labels actually propagated to running Pods.
4. Confirm namespace `commerce`.
5. Confirm Backstage backend configures cluster `dev-cluster`.
6. Confirm cluster locator/service locator resolves the right cluster.
7. Check backend logs for selected cluster and returned errors.
8. Confirm ServiceAccount has list/get permissions on pods, deployments, and events in that namespace.
9. Check DNS/TLS/network from backend to the Kubernetes API.
10. Verify plugin packages and backend architecture compatibility.

### Potential Mismatches

| Mismatch | Symptom | Fix |
|---|---|---|
| Annotation ID is `payments-api`, Pod label is `payments` | Workload not found | Align IDs |
| Label only on Deployment metadata, omitted from Pod template | Pods not found | Add label to `template.metadata.labels` |
| Wrong namespace | Resources hidden | Fix namespace selector/annotation |
| Cluster undeclared | No cluster data | Add approved cluster config |
| Expired token | 401 from Kubernetes API | Rotate/renew credential |
| RBAC lacks list pods | 403 or hidden resources | Grant minimal Role |
| Backend cannot reach API server | Timeout/TLS/DNS | Fix egress/DNS/CA |
| Incompatible plugin version | Backend fails to start or runtime error | Align package versions |

### Post-Fix Verification

- Catalog entity reprocessed.
- Plugin query returns expected resources.
- No broad out-of-scope permissions granted.
- Pods/Deployments display in the right namespace/cluster.
- Another Component remains unaffected.
- Logs contain no tokens or secrets.
- Changes committed to Git with owner review.

## 17. End-to-End Walkthrough: GitHub Plugin Returns 404

### Scenario

Entity page shows the GitHub card, yet the repository is not found.

### Investigation

1. Verify annotation `github.com/project-slug`.
2. Check value format `organization/repository`.
3. Confirm the repository exists on the target host.
4. Confirm GitHub integration config uses the exact host.
5. Verify backend credentials are injected.
6. Determine whether 404 came from Backstage proxy or the GitHub API.
7. Verify token/app installation has read access to the repository.
8. Check frontend plugin version and API client.
9. Check network/DNS/TLS from the backend.
10. Check rate limits and API paths.

### Distinguishing 404s

- Backstage route 404: frontend calls an unmounted route or wrong path.
- Proxy route 404: proxy config/path rewrite mismatches.
- Git provider 404: repository missing, wrong host, or provider hides unauthorized private resources.
- Wrong entity metadata: slug points to a different repository or lacks organization.

Some Git providers return 404 instead of 403 for private resources the caller lacks permission to view. Verify using a service identity with known permissions and provider audits.

## 18. End-to-End Walkthrough: Plugin Breaks After Upgrade

### Scenario

After upgrading Backstage packages, frontend builds fail and the backend plugin fails to initialize.

### Investigation

1. Diff commits before/after upgrade.
2. Check Node and package manager versions.
3. Inspect `package.json` and lockfile.
4. List frontend/backend plugin versions.
5. Read `peerDependencies` and release notes.
6. Check for duplicate packages.
7. Confirm backend architecture.
8. Check changed imports/exports and config schemas.
9. Create a test branch targeting one related package group.
10. Run immutable install, lint, typecheck, tests, and build.
11. Start the backend and verify plugin routes.
12. Smoke test the plugin on a representative entity.
13. Promote only after staging validation passes.

### What to Avoid

- Upgrading every dependency in one command without reviewing diffs.
- Deleting the lockfile and reinstalling on a production branch.
- Using force install to bypass peer dependencies.
- Downgrading a single shared core package when plugins require newer APIs.
- Copying backend registration snippets from another release line's example.
- Testing only compilation without testing runtime endpoints.

## 19. Creating a Minimal Reproduction

When the cause remains unclear, narrow the scope:

1. Select one test entity.
2. Keep only relevant annotations.
3. Enable only one plugin card/tab.
4. Target one sandbox endpoint or cluster.
5. Use a minimal-permission service credential.
6. Keep packages aligned to the exact lockfile.
7. Disable unrelated integrations in the lab.
8. Capture redacted requests and responses.
9. Change one variable at a time.
10. Capture the result in an issue or pull request.

Minimal reproductions isolate plugin bugs from organizational configuration. Never use production credentials or real data in reproductions.

## 20. Remediation and Recurrence Prevention

### 20.1. Annotation Governance

- Keep entity descriptors in Git.
- Standardize keys/values via templates.
- Validate YAML and catalog schemas in CI.
- Verify plugin-required annotations.
- Verify workload labels match annotations.
- Assign entity owners.
- Enforce catalog linting or custom policies.
- Avoid copying unused annotations.

### 20.2. Endpoint Governance

- Enforce config schemas.
- Separate endpoints by environment.
- Health-check downstreams.
- Manage CAs/certificates.
- Control egress.
- Use backend proxies for secret-bearing APIs.
- Configure timeouts/retries.
- Monitor request status/latency.
- Never hardcode `localhost` or personal endpoints.

### 20.3. Plugin Version Governance

- Pin package versions per release process.
- Preserve lockfiles.
- Check peer dependencies.
- Upgrade in small batches.
- Read release notes/migration guides.
- Run CI checks.
- Test both frontend and backend.
- Validate in staging.
- Maintain rollback commits and artifacts.
- Track deprecations and support policies.

### 20.4. Plugin Ownership

Every integrated plugin should have:

- Owner.
- Business purpose.
- Source repository.
- Frontend/backend package list.
- Endpoint/dependency list.
- Auth method and credential owner.
- Required annotations.
- Permission scope.
- Dashboards/alerts.
- Upgrade cadence.
- Runbook and recovery path.

## 21. Security During Plugin Investigations

- Redact `Authorization` headers, cookies, tokens, and secrets.
- Never paste raw HAR files or raw backend configs into tickets.
- Never enable full-payload debug logging in production.
- Never disable TLS verification to bypass certificate errors.
- Never open CORS wildcards to dodge preflights.
- Never grant admin roles to test permissions.
- Never register Catalog locations from untrusted sources.
- Never let backend plugins proxy to arbitrary user-supplied URLs.
- Restrict outbound hosts and request sizes.
- Assess SSRF risks when plugins read URLs from entity metadata or user inputs.
- Audit changes to endpoints, credentials, and permissions.

If an annotation can point to a URL, treat the value as untrusted input until allowlist-validated. Backend plugins must never fetch arbitrary URLs from entities without SSRF controls.

## 22. Plugin Incident Runbook

### Intake

1. Record plugin/entity/environment/version/time.
2. Assess impact scope.
3. Review recent changes.
4. Preserve redacted browser requests and backend logs.
5. Determine severity and user impact.

### Investigation

1. Verify Catalog entity and annotations.
2. Verify frontend extensions.
3. Verify backend registration and routes.
4. Identify request origin.
5. Check endpoints, DNS, TLS, and proxies.
6. Check identity, tokens, and permissions.
7. Check packages/versions/backend architecture.
8. Create a minimal reproduction if needed.

### Remediation

1. Pick one evidence-backed cause.
2. Make a minimal change on a branch.
3. Run config/schema/type/build tests.
4. Test against a lab entity/endpoint.
5. Have the plugin owner review.
6. Deploy to staging.
7. Verify metrics and logs.
8. Promote per procedure.
9. Monitor for regressions.

### Closure

1. Confirm plugin works.
2. Confirm other entities remain unaffected.
3. Confirm security controls remain enabled.
4. Document root cause and evidence.
5. Update docs/annotation schemas/config owners.
6. Create follow-up items for automation or dependency upgrades.
7. Close incident per policy.

## 23. Practice Lab: Diagnosing Three Backstage Plugin Failures

### Objective

Learners resolve three independent scenarios in a Backstage lab: mismatched annotation, unreachable endpoint, and incompatible plugin package. Each scenario requires before/after evidence while changing only one variable at a time.

### Prerequisites

- Lab Backstage app.
- A `payments-api` Component in Catalog.
- GitHub or sandbox Git provider.
- Sandbox Kubernetes cluster or mock API.
- One frontend and backend plugin.
- Browser Developer Tools.
- Backend logs.
- Package manifest and lockfile.
- Zero production credentials.

### Scenario A — Wrong Annotation

1. Replace `project-slug` or `kubernetes-id` with a wrong value.
2. Refresh/reprocess the entity.
3. Open the entity page and record symptoms.
4. Inspect Catalog metadata.
5. Inspect backend requests/responses.
6. Fix the annotation per plugin schema.
7. Align workload labels if using the Kubernetes plugin.
8. Reprocess the entity and verify displayed data.

Deliverable notes: wrong annotation key/value, affected entities, where the plugin reads the annotation, and post-fix verification.

### Scenario B — Wrong Endpoint

1. Alter endpoint hostname/path in lab config.
2. Start backend and capture logs.
3. Determine whether requests fire from browser or backend.
4. Inspect status, DNS, TLS, and proxy.
5. Restore the right endpoint.
6. Check auth/permissions.
7. Confirm requests succeed with zero secrets in logs.

Deliverable notes: failing layer, endpoint and runtime network evidence, before/after status codes.

### Scenario C — Version Mismatch

1. Create a lab branch.
2. Pick a plugin package with incompatible peer dependencies in a controlled experiment.
3. Install dependencies and record install/typecheck/build errors.
4. Inspect package versions and backend architecture.
5. Pick a compatible version per release notes.
6. Update package manifest and lockfile.
7. Run lint, typecheck, tests, and build.
8. Start backend and inspect routes/plugin.
9. Revert the branch after preserving evidence, or merge the reviewed fix.

Never intentionally break main branches or shared environments. Use isolated branches and recoverable package sets.

### Results Table

| Scenario | Symptom | Root Cause | Evidence | Fix | Regression Test |
|---|---|---|---|---|---|
| Annotation | | | | | |
| Endpoint | | | | | |
| Version | | | | | |

### Analysis Questions

- Why can an entity exist while its plugin card stays blank?
- Are annotations on a Component automatically inherited from Group or System?
- How do you tell a Backstage route 404 apart from a downstream endpoint 404?
- Why does `curl` from a laptop not prove the backend container can reach an endpoint?
- Does CORS apply to browser requests or backend requests?
- Why do GitHub `project-slug` and the GitHub catalog provider serve different purposes?
- Why must Kubernetes annotations and Pod labels match?
- Why do a developer's `kubectl` rights not prove Backstage's ServiceAccount has access?
- When are differing package versions valid vs. a mismatch?
- Why do legacy and new backend architectures require compatible integration code?
- Why is granting admin not an acceptable fix for 403?
- What evidence must be preserved to prevent recurrence?

### Completion Criteria

- Pinpoint exact entity and plugin.
- Accurately classify annotation, registration, endpoint, permission, or version errors.
- Gather evidence from Catalog, browser network, and backend logs.
- Fix annotations per schema on the right entity.
- Verify endpoints from the actual runtime.
- Grant least-privilege permissions.
- Align package versions for compatibility.
- Run validation/build/tests and smoke tests.
- Keep secrets out of logs or evidence.
- Document root cause, fix, and regression checks.

## 24. Plugin Diagnostic Checklist

### Catalog and Annotations

- [ ] Entity reference is accurate.
- [ ] Catalog entity ingested/processed.
- [ ] No unresolved processing errors.
- [ ] Annotation key spelled accurately.
- [ ] Annotation value formatted properly.
- [ ] Annotation placed on the right entity kind.
- [ ] Workload labels/namespaces match annotations if required by plugin.
- [ ] Owner and relations are valid.

### Frontend/Backend Registration

- [ ] Frontend package installed.
- [ ] Route/entity extension registered.
- [ ] Permissions do not hide the plugin unintentionally.
- [ ] Backend package installed.
- [ ] Backend plugin initializes cleanly.
- [ ] Routes mounted.
- [ ] Backend architecture matches plugin version.

### Endpoint and Network

- [ ] Request path and base URL are accurate.
- [ ] Determined whether request runs from browser or backend.
- [ ] DNS resolves from the right runtime.
- [ ] TLS certificates and CA chains are valid.
- [ ] Proxy/reverse proxy paths are right.
- [ ] CORS configured only when browsers make cross-origin calls.
- [ ] Timeouts/retries are bounded.
- [ ] Egress allowlists are accurate.

### Identity and Permissions

- [ ] User identity valid.
- [ ] Backstage permissions appropriate.
- [ ] Service credentials injected.
- [ ] Tokens unexpired with right scopes.
- [ ] Downstream roles target exact resources.
- [ ] No broad admin permissions granted.
- [ ] Secrets redacted from logs.

### Version and Validation

- [ ] Node/package manager versions match.
- [ ] Package manifest and lockfile synchronized.
- [ ] Peer dependencies satisfied.
- [ ] No unintended duplicate packages.
- [ ] Frontend/backend plugin versions compatible.
- [ ] Config schema check passes.
- [ ] Lint/typecheck/tests/build pass.
- [ ] Staging smoke tests pass.
- [ ] Rollback path and owner recorded.

## 25. Self-Assessment

Learners complete the lesson when they can determine which layer a plugin is failing at, present sufficient evidence distinguishing annotations, frontend registration, backend routes, endpoints, permissions, and package compatibility, fix the true cause, and prove the plugin works again.

**Mistakes to avoid:** editing annotations before entities ingest; putting annotations on the wrong entity kind; confusing Backstage 404s with downstream 404s; testing endpoints only from a laptop; opening CORS wildcards; disabling TLS verification; granting admin for 403s; force-installing incompatible dependencies; mixing legacy backend and new backend registrations; and logging tokens while debugging.

The end result is a repeatable troubleshooting process: start from the actual entity and request, inspect layers in order, make controlled edits, verify under matching before/after conditions, and record root causes to prevent recurrence.
