# Packaging, Staging Deployment, and Testing Self-Service Flows

> **Chapter:** Hands-on Exercise  
> **Module:** DEVOPS_BACKSTAGE — building a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience. Practicing plugin development, DevOps tool integration, identity management, and secure portal deployment.

## Exercise Objectives

This hands-on exercise takes a Backstage Developer Portal from source code to staging, then verifies self-service journeys from the perspectives of both developers and the platform team.

After completing this exercise, you will be able to:

1. Identify frontend, backend, plugins, and dependencies that need packaging.
2. Produce artifacts traceable from commit to image digest.
3. Separate staging configuration from secrets and supply them securely at runtime.
4. Deploy the portal to Kubernetes or an equivalent container platform.
5. Verify sign-in, User/Group mapping, and access permissions.
6. Register a Component with owner, System, API, Resource, and TechDocs links.
7. Run a Software Template to create a repository, publish source code, and register the entity.
8. Build, publish, and read TechDocs from staging.
9. Verify plugins integrating Git, CI/CD, Kubernetes, or code quality tools.
10. Test happy paths, permission failures, missing metadata, unavailable dependencies, and rollbacks.

## 1. Problem Statement and Lab Scope

An organization builds a Developer Portal so product teams can discover services, identify responsible teams, create new services following standards, and read operational documentation in one place.

The staging portal must prove the following flows:

| Flow | Expected Outcome |
|---|---|
| Sign-in | Developers sign in using the configured identity provider |
| User recognition | Identity maps to a User entity and appropriate groups |
| Software Catalog | Component displays owner, lifecycle, system, repository, and dependencies |
| Software Template | Developers create a new repository from an approved template |
| Catalog registration | New entity appears after the repository is published |
| TechDocs | Documentation is built, published, and opened from the Component page |
| Plugin integration | Portal displays DevOps data within authorized scope |
| Authorization | Developers, owners, and platform admins act only within granted scope |

Use a Backstage app already initialized and running in development. This exercise standardizes how to build, configure integrations, deploy to staging, and verify end-to-end behavior.

**Never use production tokens, production repositories, or real user data in the lab.** Create dedicated projects, repositories, namespaces, and credentials for staging.

### 1.1. Target Architecture

```mermaid
flowchart LR
    Dev[Developer] -->|HTTPS / SSO| Ingress[Ingress / Load Balancer]
    Ingress --> Portal[Backstage App + Backend]
    Portal --> Auth[Identity Provider]
    Portal --> Catalog[Software Catalog]
    Portal --> Scaffolder[Software Templates]
    Portal --> Docs[TechDocs]
    Portal --> Plugins[DevOps Plugins]
    Catalog --> Git[Git Repositories]
    Scaffolder --> Git
    Scaffolder --> CI[CI Pipeline]
    Docs --> Store[TechDocs Storage]
    Plugins --> K8s[Kubernetes / Delivery Tools]
    Portal --> Obs[Logs / Metrics / Traces]
```

The frontend provides the portal UI; the backend handles APIs, catalog ingestion, scaffolder tasks, TechDocs, authentication, and proxy/plugin services. Some plugins require both frontend and backend packages or separate backend modules.

### 1.2. Prerequisites

- Backstage source repository and access to staging repositories.
- Node.js and package manager matching the exact versions pinned by the project.
- Container runtime and staging registry.
- Staging Kubernetes namespace or equivalent container platform.
- DNS hostname and TLS certificate.
- Test identity provider, such as GitHub OAuth/OIDC or an internal provider.
- Git provider integration and sample repositories.
- Dedicated object storage for TechDocs if using a remote publisher.
- Test accounts with developer, owner, and platform admin roles.
- Dashboards/logging for backend, ingress, and scaffolder tasks.

## 2. Inspecting Source and Identifying Artifacts

A Backstage app created from the app template typically has a structure similar to:

| Path | Role |
|---|---|
| `packages/app` | Frontend application and UI configuration |
| `packages/backend` | Backend entry point and backend plugins/modules |
| `plugins` | Internal plugins or custom-developed plugins |
| `app-config.yaml` | Shared configuration |
| `app-config.local.yaml` | Local development configuration if used by the project |
| `app-config.production.yaml` | Production/staging runtime configuration per repo convention |
| `catalog-info.yaml` | Metadata of the portal or component |
| `yarn.lock` | Locks the dependency tree |
| `.yarnrc.yml` | Package manager configuration in Yarn Berry |
| `Dockerfile` | Image build/runtime definition |

File names and scripts may vary across Backstage releases or customized repos. Read the package manifests and run scripts that actually exist in the project; do not blindly copy commands from other repos.

### 2.1. Pinning Versions and Dependencies

Record in the release manifest:

- Git commit SHA.
- Node.js version.
- Yarn/package manager version.
- Backstage package versions.
- Lockfile checksum.
- Enabled plugins and backend modules.
- Staging config revision.
- Build timestamp and CI run ID.

Backstage packages should be upgraded as a compatible dependency set matching the framework version in use. Avoid mixing frontend/backend packages across incompatible versions.

Example environment inspection:

```bash
node --version
yarn --version
git rev-parse HEAD
git status --short
```

If the working tree has uncommitted changes, record them before building artifacts. Staging artifacts must be built from a well-defined commit so they are reproducible.

### 2.2. Checking Backend Plugin Registrations

Verify the backend has registered required modules:

- App backend to serve the frontend bundle.
- Catalog backend and entity providers.
- Scaffolder backend and actions.
- TechDocs backend if the portal uses the TechDocs API.
- Authentication backend/providers.
- Permission backend and policy if the permission framework is enabled.
- Proxy backend if plugins call DevOps systems via proxy.
- Search backend if the portal requires centralized search.
- Specific backend modules for Kubernetes, GitHub, or internal tool plugins.

The new Backstage backend system typically registers modules at the backend entry point; legacy apps may use different backend plugin configurations. Having a package in dependencies does not prove the module is registered. Verify the backend starts up and corresponding routes/APIs respond.

### 2.3. Creating a Plugin Inventory

For each plugin, document:
- Frontend/backend packages and registered modules.
- Required configuration.
- Required secrets.
- External endpoints called.
- Minimal permissions required.
- Verification test cases.
- Behavior when dependencies are unavailable.

Do not enable plugins lacking credentials or identified owners just to make the UI look complete. Misconfigured plugins can crash the backend, leak data, or slow down the portal.

## 3. Preparing Environment-Specific Configuration

Use shared configuration files for non-sensitive values, staging files for specific hostnames/integrations, and environment variables or a secret manager for credentials.

### 3.1. URLs and CORS

Example staging configuration:

```yaml
app:
  title: Developer Portal - Staging
  baseUrl: https://backstage-staging.example.internal

backend:
  baseUrl: https://backstage-staging.example.internal
  listen:
    port: 7007
  cors:
    origin: https://backstage-staging.example.internal
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
```

URLs must match DNS, ingress, and the identity provider's callback URLs. Do not leave `localhost` in staging configuration. Enable CORS only for necessary origins; never use wildcards combined with credentials.

### 3.2. Authentication and Identity Resolution

Example using GitHub OAuth for staging:

```yaml
auth:
  environment: staging
  providers:
    github:
      staging:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: usernameMatchingUserEntityName
```

This is an illustrative configuration. Providers, callback URLs, and resolvers must match your Backstage version, identity provider, and organizational User entity naming conventions.

The resolver requires a matching User entity in the catalog. Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: developer-a
spec:
  profile:
    displayName: Developer A
    email: developer-a@example.internal
  memberOf:
    - platform-team
```

Corresponding Group entity:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-team
spec:
  type: team
  children: []
  members:
    - developer-a
```

This is simulated data. In an organization, sync Users/Groups from an approved directory and designate an update owner. Never resolve identities solely by display name; stable, unique identifiers are required.

**Mandatory checks:**
1. Unauthenticated users cannot access APIs requiring authentication.
2. User entities are accurately resolved by the resolver.
3. Users are not mis-mapped when emails/usernames collide or change.
4. Group memberships and owner relationships render properly.
5. Callback URLs use HTTPS staging only and never point to `localhost`.

Do not enable a resolver that allows anyone to sign in without a User entity in the catalog in shared environments.

### 3.3. Git Provider Integration

Example GitHub integration config:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

The token is only an example for staging. Prefer a GitHub App or minimally scoped credentials restricted to required organizations/repositories. Scaffolder publishing may need write permissions; catalog ingestion typically needs only metadata and content read permissions.

Do not place tokens in committed YAML. Provide tokens via a secret manager/Kubernetes Secret, rotate per policy, and never print secret values to logs.

### 3.4. Catalog Locations and Metadata

The Catalog can ingest entities from repositories, URLs, or providers. Add only locations belonging to the organization or approved sources.

Sample Component entity:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: inventory-api
  description: Inventory management API
  annotations:
    github.com/project-slug: example-org/inventory-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: group:default/platform-team
  system: inventory
  dependsOn:
    - resource:default/inventory-db
```

Verify:
- `metadata.name` is unique within the catalog.
- `spec.owner` points to a real User/Group entity.
- System and dependency references exist if declared.
- Git repository slug is accurate.
- TechDocs reference points to the directory containing docs.
- Entities are ingested from trusted sources and can be refreshed.

Do not allow arbitrary repositories to self-declare arbitrary owners without validation rules. Owner metadata is critical operational data: it determines who is accountable and who receives notifications.

## 4. Packaging a Software Template for Self-Service

Software Templates enable developers to create services following organizational standards. In the lab, create a minimal template that:
1. Collects service name, owner, and target repository.
2. Generates a skeleton from the template.
3. Writes catalog metadata and starter documentation.
4. Publishes the repository to the Git provider.
5. Registers the catalog entity.
6. Returns links to the repository and catalog page.

### 4.1. Declaring the Template

Example `template.yaml`:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-service-staging
  title: Create Node.js service
  description: Create a service conforming to platform team standards for staging
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Service details
      required:
        - name
        - owner
        - repoUrl
      properties:
        name:
          title: Service name
          type: string
          pattern: '^[a-z][a-z0-9-]{2,30}$'
        owner:
          title: Owner group
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group
        repoUrl:
          title: Target repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
  steps:
    - id: fetch
      name: Generate from skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          owner: ${{ parameters.owner }}
    - id: publish
      name: Publish repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: Service ${{ parameters.name }}
        defaultBranch: main
    - id: register
      name: Register in Software Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Open in Software Catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
```

The template assumes the backend has the `publish:github` action installed and valid GitHub credentials. If the action belongs to a separate module, install the package and register that module. Do not assume an action exists simply because template YAML parses successfully.

### 4.2. The Skeleton Must Produce Usable Metadata

Minimal repository skeleton:

```text
skeleton/
  catalog-info.yaml
  README.md
  mkdocs.yml
  docs/
    index.md
  src/
    .gitkeep
```

Example catalog metadata in the skeleton:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: Service generated from Backstage Software Template
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
```

Entity names must be normalized and checked for uniqueness prior to publishing. Owner must be a valid entity reference. Never allow a template to create a repository missing `catalog-info.yaml` or having an empty owner.

### 4.3. Scaffolder Permissions

Verify permissions on both UI and backend:
- Who can view the template?
- Who can execute the template?
- Who can select owners?
- Who can publish to organizations/repositories?
- Who can create or update catalog entities?
- Who can use actions that access external systems?

Do not grant admin privileges to all developers just to make templates run. Use a GitHub App or staging token with least-privilege permissions scoped to target organizations/repositories, and audit all publishes.

### 4.4. Testing Template Failures

Test these scenarios:
- Invalid service name.
- Non-existent owner or user unauthorized to pick that owner.
- Repository already exists.
- Git provider unreachable.
- Publish succeeds but catalog registration fails.
- Action times out or is retried.
- User lacks permission to execute the template.

Task logs need clear reasons without leaking tokens. If publish succeeds but registration fails, provide guidance on retrying registration without creating duplicate repositories.

## 5. Packaging TechDocs

TechDocs places technical documentation next to services and APIs in the catalog. The exercise must prove documentation is built, published, and readable from the staging portal.

### 5.1. Documentation Structure

Example repository:

```text
inventory-api/
  catalog-info.yaml
  mkdocs.yml
  docs/
    index.md
    architecture.md
    operations/
      runbook.md
```

Example `mkdocs.yml`:

```yaml
site_name: Inventory API
nav:
  - Overview: index.md
  - Architecture: architecture.md
  - Operations:
      - Runbook: operations/runbook.md
plugins:
  - techdocs-core
```

In the catalog entity, the `backstage.io/techdocs-ref: dir:.` annotation indicates documentation lives in the same repository as the entity. If docs are located elsewhere, update the reference to match the layout.

### 5.2. Choosing Build Mode and Publisher

For shared staging, consider building docs in CI and publishing to object storage or an organization-supported publisher:

- **Local builder:** backend generates docs on demand; suitable for some dev environments, but requires controlling resources and generator permissions.
- **External builder:** CI or a separate pipeline builds and publishes docs; suitable when controlling artifacts, auditing, and offloading build work from the portal.
- **Publisher:** stores TechDocs outputs in configured object storage or backend storage.

Illustrative S3 publisher example:

```yaml
techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: ${TECHDOCS_BUCKET}
      region: ${AWS_REGION}
```

Field names and credentials depend on the publisher package and Backstage version. Use a dedicated bucket/prefix for staging, restricting write access to pipelines and read access to the portal. Never let a staging pipeline overwrite production documentation.

### 5.3. Verifying TechDocs

1. Pipeline locates the right catalog entity and docs directory.
2. Generator builds cleanly without missing navigation pages.
3. Publisher uploads artifacts to the right staging bucket/prefix.
4. Catalog entity has the correct TechDocs annotation.
5. Component page opens TechDocs.
6. Users without permission to read sensitive repositories/docs do not receive out-of-scope content.
7. Build failures surface an investigable state; do not serve stale docs as if freshly built.

Never put secrets, private keys, access tokens, or customer data into TechDocs. TechDocs is not a substitute for a confidential document management system.

## 6. Integrating DevOps Plugins in Staging

Only enable plugins with clear owners, data sources, auth, and test plans.

| Integration | Purpose | Staging Verification |
|---|---|---|
| GitHub | Repositories, pull requests, ownership, source links | Correct repository and users see only permitted content |
| CI/CD | Build/deploy status | Build ID and commit match the Component |
| Kubernetes | Workloads, Pods, deployment health | Accesses only staging cluster and allowed namespaces |
| Argo CD | Application sync/health | Status matches the staging app |
| SonarQube/scanners | Quality and security findings | Links to right project, no token leakage |
| Search | Search Components, APIs, docs | Results reflect ingested entities and access permissions |

### 6.1. Backend Proxy and Secrets

If plugins call external systems via the backend proxy, configure explicit endpoints, target host controls, and credentials. Never create an open proxy to arbitrary user-supplied URLs; doing so risks SSRF or turning the portal into an unauthorized internal pivot.

Principles:
- Allowlist only needed hosts and paths.
- Never allow browsers to read secrets.
- Never log `Authorization` headers.
- Bound timeouts and retries.
- Distinguish authentication, permission, network, and service unavailable errors.
- Use read-only credentials if the plugin only displays data.

### 6.2. Kubernetes Plugin

The staging service account should only have read permissions on displayed resources in permitted namespaces. Never use `cluster-admin`. Verify:
- Cluster locator points to the right staging cluster.
- TLS verification is enabled with a valid CA.
- Namespace allowlist is accurate.
- Service account token is provided via a secret manager.
- Production workloads are not exposed to staging users unless approved.

## 7. Permission Framework and Self-Service Permissions

Authentication answers "who is the user"; authorization answers "what is the user allowed to do". Both layers must be tested separately.

### 7.1. Lab Roles

| Role | Expected Permissions |
|---|---|
| Developer | Sign in, view permitted catalog items, run authorized templates |
| Component owner | Manage metadata/docs for owned components within scope |
| Platform engineer | Manage templates, integrations, and catalog standards |
| Portal admin | Administer configuration and permissions under controlled procedures |

Roles are illustrative. Real mappings should be driven by Groups/ownership and organizational permission policies, avoiding hardcoding usernames in plugin logic.

### 7.2. Enabling and Testing Permissions

When using the Backstage permission framework, verify:
- Permission backend and policy are registered correctly.
- Plugins support the permission framework for protected actions.
- Policy defaults safely.
- Owner conditions are checked via trusted entity relationships.
- Actions creating repositories, registering entities, or reading sensitive data enforce backend authorization.
- Hiding UI buttons is never treated as the sole security layer.

Test the same operation with a developer outside the owner group and a member of the owner group. The backend must reject unauthorized requests even when called directly via API.

## 8. Building and Quality Checks Before Image Creation

Run steps in CI on a pinned commit:

```bash
yarn install --immutable
yarn tsc
yarn lint
yarn test
yarn build:backend
```

This is an example for a repo using Yarn Berry with matching scripts. If using another package manager or scripts, run the commands pinned in the repository and record actual versions. Never skip tests simply because the frontend dev server runs.

Build checklist:
- Lockfile used in immutable mode.
- TypeScript and lint pass with no release-blocking errors.
- Custom plugin unit/contract tests pass.
- Backend starts under production/staging config.
- Frontend bundle is served by the backend or the right hosting path.
- No secrets exist in source, public source maps, or build logs.
- Dependencies and container images are scanned per policy.
- Images are tagged with commit/release labels and recorded by digest.

### 8.1. Docker Image

Use the Dockerfile generated/maintained in the Backstage repository and verify it packages the backend bundle, workspace dependencies, static frontend assets, and required config. Never copy only one build folder if the backend runtime depends on other workspace packages.

Example building a staging image:

```bash
docker build \
  -f packages/backend/Dockerfile \
  -t registry.example.internal/platform/backstage:staging-<commit> \
  .
docker push registry.example.internal/platform/backstage:staging-<commit>
docker inspect registry.example.internal/platform/backstage:staging-<commit>
```

Commit tags help traceability, but deployments should pin image digests so mutable tags cannot point to a different artifact. Record the digest in the release manifest.

### 8.2. Release Manifest

```yaml
release:
  application: backstage
  environment: staging
  git_commit: "<commit-sha>"
  image: "registry.example.internal/platform/backstage@sha256:<digest>"
  config_revision: "staging-config-v3"
  techdocs_revision: "<docs-build-id>"
  built_at: "<UTC timestamp>"
  ci_run: "<pipeline-run-id>"
```

Bracketed values are placeholders to be replaced by real build data. Do not use this example directly as a deployment manifest.

## 9. Deploying to Staging Kubernetes

### 9.1. Namespace and Configuration

Create a dedicated staging namespace. Separate:
- ConfigMap for non-sensitive configuration.
- Secrets or external secret integration for credentials.
- Dedicated ServiceAccount for Backstage.
- Network policies/egress policies if enforced by the cluster.
- Ingress hostname and TLS.
- Resource requests/limits.
- Persistent storage only if backend/plugins genuinely require it; never rely on container filesystems for durable state.

Condensed Deployment example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
  namespace: backstage-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      serviceAccountName: backstage-staging
      containers:
        - name: backstage
          image: registry.example.internal/platform/backstage@sha256:<digest>
          ports:
            - name: http
              containerPort: 7007
          envFrom:
            - configMapRef:
                name: backstage-staging-env
            - secretRef:
                name: backstage-staging-secrets
          readinessProbe:
            httpGet:
              path: /healthcheck
              port: http
            initialDelaySeconds: 20
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /healthcheck
              port: http
            initialDelaySeconds: 40
            periodSeconds: 20
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 2Gi
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
```

This is an illustrative skeleton. Health endpoints depend on the backend/version and how the app registers the root HTTP router; verify the actual route before applying. If readiness and liveness share an endpoint, consider separating check levels so transient external dependency failures do not trigger restart loops. Size CPU/memory from staging load tests rather than treating example numbers as production sizing.

Internal Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: backstage
  namespace: backstage-staging
spec:
  selector:
    app: backstage
  ports:
    - name: http
      port: 80
      targetPort: http
```

Ingress requires:
- Valid HTTPS and certificates.
- Host matching `app.baseUrl` and `backend.baseUrl`.
- Auth provider callback paths routed accurately.
- Sufficient request body size/timeout for scaffolder tasks.
- Proper forwarded headers and trusted proxies configured.
- No backend admin/debug endpoints exposed to the internet.

### 9.2. Verifying the Rollout

Example observation commands:

```bash
kubectl -n backstage-staging get deploy,pods,svc,ingress
kubectl -n backstage-staging rollout status deployment/backstage --timeout=5m
kubectl -n backstage-staging describe deployment/backstage
kubectl -n backstage-staging logs deployment/backstage --tail=200
```

Verify:
1. Desired replicas and available replicas match.
2. Pods are not crash-looping or Pending.
3. Backend logs have no config schema, missing secret, or plugin initialization errors.
4. Service has Ready endpoints.
5. Ingress has correct hostname and TLS.
6. Portal loads the frontend bundle and calls backend APIs cleanly.
7. Sign-in callbacks return to the exact staging hostname.

### 9.3. Observing Staging

Collect:
- Request rate, 4xx/5xx counts, p50/p95/p99 latency.
- Backend CPU/memory, restarts, and process health.
- Catalog refresh duration and ingestion errors.
- Scaffolder task duration, failures, and retries.
- TechDocs build/publish failures.
- Plugin API latency and dependency errors.
- Authentication failures and permission denials.
- Ingress TLS/5xx errors and upstream timeouts.

Never log tokens, cookies, authorization headers, private keys, or unnecessary personal data. Use release IDs to correlate logs, traces, and CI runs.

## 10. End-to-End Self-Service Testing

Execute each test using staging developer accounts. Record timestamps, outcomes, entity references, task IDs, and evidence.

### 10.1. Flow A — Sign-In and Identity

1. Open the staging hostname over HTTPS.
2. Sign in with a test account.
3. Verify the User entity resolves.
4. Open profile and verify name/groups.
5. Sign out and attempt to access protected routes/APIs.
6. Test with an account not yet in the catalog to verify policy behavior.

**PASS when:** login completes, identity maps to one exact User entity, group memberships are accurate, and unauthorized requests are rejected on the backend.

### 10.2. Flow B — Software Catalog and Ownership

1. Import or ingest a repository containing `catalog-info.yaml`.
2. Open the Component in the catalog.
3. Verify owner, lifecycle, system, repository annotation, and dependencies.
4. Open the owner/group page and verify relations.
5. Intentionally edit metadata in the staging repository and refresh the catalog.
6. Check error handling when an owner reference does not exist or entity names collide.

**PASS when:** entity appears, metadata and relationships are accurate, ingestion errors provide clear reasons, and owners are not misassigned automatically.

### 10.3. Flow C — Software Template

1. Sign in as a test developer.
2. Select the `node-service-staging` template.
3. Enter a valid service name, valid owner, and new staging repository.
4. Review inputs before submitting.
5. Run the template and watch task logs.
6. Verify the repository is created with the skeleton and `catalog-info.yaml`.
7. Verify the new entity is registered in the Software Catalog.
8. Open output links to the repository and Component.
9. Rerun with a duplicate repository name to verify errors are handled safely.

**PASS when:** the template creates the right repository, owner, and metadata; task logs do not leak credentials; catalog registration succeeds or provides a clear retry path.

### 10.4. Flow D — TechDocs

1. Open the newly created Component.
2. Open the TechDocs tab.
3. Verify navigation and documentation pages.
4. Edit a page in the staging repo and run the docs pipeline.
5. Verify the new docs revision is published.
6. Test a build failure: error state is clearly surfaced and stale documentation is not mistaken for a fresh build.

**PASS when:** the right entity opens the right docs artifact, build revisions are traceable, and content contains no secrets.

### 10.5. Flow E — Integrated Plugins

For each enabled plugin:
1. Open the Component or plugin page.
2. Verify repository/project/cluster/application matches the staging environment.
3. Verify up-to-date data and source links.
4. Test with an insufficiently privileged user.
5. Make a test dependency unavailable to confirm errors display cleanly.
6. Inspect browser network traffic and backend logs to ensure no secrets reach the frontend.

**PASS when:** plugins read accurate data, respect permissions, and dependency errors do not crash the entire portal.

### 10.6. Summary Test Matrix

| ID | Role | Action | Expected Result |
|---|---|---|---|
| ST-01 | Developer | Login | Identity resolves |
| ST-02 | Developer | Open Component | Owner and metadata accurate |
| ST-03 | Developer | Run valid template | Repository created |
| ST-04 | Developer | Run template with invalid owner | Validation/authorization rejects |
| ST-05 | Developer | Publish duplicate repository | Task fails safely, does not overwrite |
| ST-06 | Developer | Open TechDocs | Correct docs revision |
| ST-07 | Component owner | View team's component | Allowed per policy |
| ST-08 | Non-member developer | Attempt owner-only action | Backend rejects |
| ST-09 | Platform engineer | Manage staging templates | Allowed per policy |
| ST-10 | Developer | View Kubernetes plugin | Sees only permitted cluster/namespaces |
| ST-11 | Developer | Call API without session | Appropriate unauthorized/forbidden |
| ST-12 | Platform engineer | Plugin dependency unavailable | Portal stays up with error message |
| ST-13 | Operator | Inspect task logs | Contains no secrets |
| ST-14 | Operator | Bad new image deploy | Can roll back to prior digest |

## 11. Security Checks Before Opening Staging to Developers

The Backstage portal can hold privileges to create repositories, read metadata, and access operational tools. Security testing must cover frontend, backend, integrations, and actions.

### 11.1. Secret Management

- Secrets are not committed to Git or baked into image layers.
- Runtime receives secrets via secret manager/external secrets or protected Kubernetes Secrets.
- Tokens have appropriate scopes and lifetimes.
- Secrets are never returned in API responses, scaffolder outputs, or logs.
- Revocation/rotation workflows exist and are verified post-rotation.

### 11.2. Network and Proxy

- Allowlist only necessary upstreams.
- Block arbitrary user-supplied URLs to prevent SSRF.
- Verify upstream TLS certificates.
- Never disable TLS verification just to make staging work.
- Restrict backend egress.
- Bound timeouts and response sizes.

### 11.3. Authorization

- Protect APIs on the backend; UI visibility does not replace authorization.
- Check owner-based access via catalog relationships.
- Scaffolder actions with side effects require policy and auditing.
- Kubernetes service accounts have only minimal read-only permissions in displayed namespaces.
- Separate admin roles from developer roles.
- Record who ran templates, published repositories, and changed metadata.

### 11.4. Container Hardening

- Run as a non-root user.
- Do not run privileged.
- Pin image digests.
- Scan images and dependencies.
- Bound CPU/memory and filesystem writes.
- Update base images per policy.
- Do not expose unnecessary ports/debug interfaces.
- Ensure pods/service accounts do not auto-mount tokens if unused.

## 12. Staging Rollback and Recovery

### 12.1. Rollback Triggers

Roll back or pause the release when:
- Backend fails to start due to config/plugin errors.
- Sign-in callbacks or identity resolution fail broadly.
- Catalog refreshes or scaffolder tasks cause uncontrolled errors.
- Permission policies grant unintended access.
- Plugin integrations leak data or call the wrong environment.
- Error rates/latency exceed staging thresholds.
- Image does not match the approved digest.

Permission failures or secret leaks require halting the affected flow immediately, revoking credentials if needed, and filing an incident.

### 12.2. Rollback Procedure

1. Halt promotion or test traffic.
2. Record release ID, image digest, config revision, and timestamp.
3. Revert Deployment to the previous image digest.
4. Restore ConfigMap/Secret references per the release manifest.
5. Wait for Pods to become Ready and test login, catalog API, scaffolder API, and TechDocs.
6. Verify integrations no longer use credentials or endpoints from the faulty release.
7. Inspect already created repositories and running tasks.
8. Record root cause, impact, and data handling decisions.

Example rollback using versioned manifests:

```bash
kubectl -n backstage-staging apply -f releases/backstage-staging-previous.yaml
kubectl -n backstage-staging rollout status deployment/backstage --timeout=5m
kubectl -n backstage-staging get pods -l app=backstage
```

Do not swap only the image if the release also changed config, permission policies, plugin registrations, or external resources. A Software Template may have already created a repository; rolling back the portal does not delete that repository. Only clean up lab-created resources after checking owners and retention policies.

### 12.3. Roll-Forward and Already Created Data

Some actions cannot be undone by swapping images:
- Published repositories.
- Registered catalog entities.
- Uploaded TechDocs artifacts.
- Exposed secrets or revoked credentials.
- Triggered CI pipelines or deployments.

Compensating actions are required: archive test repositories, remove invalid catalog locations, publish a corrective docs revision, rotate credentials, or run corrective pipelines. Never arbitrarily delete shared repositories or data just to clean up a test run.

## 13. Staging Acceptance Checklist

### Artifacts and Deployment
- [ ] Build originates from an identified commit.
- [ ] Lockfile and package manager are pinned.
- [ ] Tests, typecheck, lint, and build pass.
- [ ] Image scan passes policy and image is pinned by digest.
- [ ] Staging config is separated with no `localhost` remaining.
- [ ] Secrets are absent from source/images/logs.
- [ ] Deployment, Service, Ingress, TLS, and health checks work.
- [ ] Logs/metrics/traces carry the release ID.

### Identity and Catalog
- [ ] Login provider and callback URLs match staging.
- [ ] User/Group identity resolution is accurate.
- [ ] Components have valid owners.
- [ ] System/API/Resource relationships resolve.
- [ ] Catalog refreshes and ingestion errors are observable.
- [ ] Repository sources are trusted with allowlist rules.

### Self-Service and Docs
- [ ] Software Templates validate inputs.
- [ ] Repository publish succeeds with least privilege.
- [ ] Catalog registration succeeds.
- [ ] Retry/error paths do not create duplicate repositories or overwrite content.
- [ ] TechDocs builds and publishes to the right staging storage.
- [ ] Component page opens the right docs revision.

### Plugins and Security
- [ ] Backend/frontend plugins are fully registered.
- [ ] Integrations access only authorized staging systems.
- [ ] Permissions are enforced on the backend.
- [ ] Kubernetes plugin does not use `cluster-admin`.
- [ ] Proxy allowlists and TLS verification work.
- [ ] No secrets appear in browser network traffic/logs.

### Operations
- [ ] Dashboards and alerts exist for backend/integrations.
- [ ] Owners and contacts exist for each integration.
- [ ] Release manifests and rollback artifacts exist.
- [ ] Image + config rollback has been rehearsed.
- [ ] Side effects of templates/TechDocs have been handled.
- [ ] Test report exists with PASS/FAIL, evidence, and sign-off.

## 14. Exercise Deliverables

Submit a staging handoff bundle containing:

| Deliverable | Contents |
|---|---|
| Source revision | Commit SHA, lockfile, and plugin list |
| Build evidence | CI run, test/typecheck/lint/build outputs |
| Image identity | Registry path and immutable digest |
| Runtime config inventory | Config keys, secret references, and owners; no secret values |
| Deployment evidence | Namespace, Deployment, Service, Ingress, rollout status |
| Identity test | Login and User/Group resolution results |
| Catalog test | Entity refs, owner relationships, and ingestion results |
| Template test | Task ID, repository URL, and registered `entityRef` |
| TechDocs test | Build ID, publisher location/prefix, and docs URL |
| Plugin test | Plugin, upstream, permissions, and results |
| Security evidence | Scans, RBAC review, secret checks, and authorization tests |
| Rollback evidence | Before/after digest/config revision, recovery duration |
| Open issues | Remaining issues, severity, owner, and deadline |

Do not attach tokens, private keys, cookies, access headers, or personal data to the bundle.

## 15. Completion Criteria

The hands-on exercise passes when a staging developer can:

1. Sign in and resolve to the right identity.
2. Find a Component and identify its owner.
3. Run a Software Template with valid inputs.
4. Receive a newly published repository and registered catalog entity.
5. Open the Component's TechDocs.
6. View data from integrated plugins within authorized scope.
7. Be denied when attempting unauthorized actions.
8. Complete the journey without requiring a platform engineer to manually execute routine steps.

The platform team must demonstrate:
- Reproducible artifacts and configurations.
- Restricted secrets and integration permissions.
- Healthy and observable backend/ingress.
- Clear surfacing of dependency failures without destabilizing the portal.
- Rehearsed image/config rollback and side-effect handling.

A portal that merely displays a list of plugins is not yet a complete self-service experience. The flow succeeds only when developers complete tasks end-to-end, metadata and ownership are accurate, documentation is accessible, and every action is properly authorized.

## 16. Self-Check Questions

**Question 1.** Why must images be pinned by digest instead of relying solely on a `staging` tag?

*Suggested answer:* Tags can be updated to point to different images. Digests uniquely identify the exact tested artifact and enable traceability/rollback.

**Question 2.** Why are User entities in the catalog important for authentication resolvers?

*Suggested answer:* Resolvers map external provider identities to internal identities. If Users/Groups do not exist or naming mismatches, users may fail to sign in or map incorrectly.

**Question 3.** A Software Template publishes a repository successfully, but `catalog:register` fails. How should this be handled?

*Suggested answer:* Record the created repository, preserve task evidence, inspect the catalog location, and retry registration idempotently; do not rerun the entire template to create a duplicate repository.

**Question 4.** Why should `cluster-admin` never be granted to the Kubernetes plugin?

*Suggested answer:* The plugin typically only needs to read a subset of resources. `cluster-admin` grants mutate/delete privileges and amplifies the blast radius if a token or backend is compromised.

**Question 5.** TechDocs builds successfully on a developer's machine, but staging does not display docs. Which layers need inspection?

*Suggested answer:* Catalog annotations/references, CI generator, publisher configuration, storage prefix/permissions, backend TechDocs plugin, and entity refresh.

**Question 6.** Why is hiding action buttons in the UI insufficient to enforce permissions?

*Suggested answer:* Users can invoke APIs directly. Authorization must be enforced on the backend for each action/resource.

**Question 7.** Does rolling back the portal delete repositories created by templates?

*Suggested answer:* No. Repositories are independent external side effects; separate compensating workflows and approvals are needed.

**Question 8.** When is staging ready to advance to a production readiness review?

*Suggested answer:* When identity, catalog, template, docs, and plugin flows pass; artifacts/config are traceable; security/permissions pass; rollback has been rehearsed; and open issues have clear owners and severities.

## Conclusion

Deploying Backstage to staging validates an internal product's self-service capabilities, not just whether a container starts. Package source from a pinned commit, pin image digests, separate config from secrets, deploy with health checks and observability, and verify sign-in, ownership, catalog, templates, TechDocs, and integrated plugins.

Only when developers can create repositories, register services, read documentation, and access tools under appropriate permissions does the portal prove its self-service value. Save evidence, test failure modes, and rehearse both image and config rollbacks before proposing promotion to production.
