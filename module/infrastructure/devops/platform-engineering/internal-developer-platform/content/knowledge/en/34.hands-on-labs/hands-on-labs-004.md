# Designing a Golden Path with Templates, Pipelines, Documentation, and Observability Configuration

> **Chapter:** Hands-on Labs  
> **Module scope:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — designing an Internal Developer Platform as an internal product that enables developers to self-serve service creation, resource provisioning, and deployment through standardized paths. An IDP combines a service catalog, templates, self-service APIs, guardrails, platform operations, and measuring developer experience.  
> **Lab goal:** Create an end-to-end golden path for a sample HTTP service: from initializing a repository via a template, declaring metadata/ownership, validating and publishing through a pipeline, deploying to a test environment, to usage/operational documentation and logs/metrics/traces/alerts.  
> **Note:** Configuration files use illustrative namespaces and endpoints. Replace them with contracts, runners, registries, clusters, policy engines, and observability backends approved by your organization. Do not place real credentials in repositories or examples.

## Learning objectives

After the lab, you will be able to:

1. Define a golden path from the developer journey and platform capability contracts.
2. Choose a sample service, prerequisites, inputs, outputs, and acceptance criteria.
3. Design a template with metadata, owner, safe defaults, and extension points.
4. Generate a repository with consistent structure, service catalog metadata, and runtime configuration.
5. Build a pipeline for code checks, testing, scanning, building, publishing, deploying, and verifying.
6. Apply guardrails for identity, secrets, resource limits, probes, and image provenance.
7. Write a README, API/config reference, troubleshooting guide, and operational runbook.
8. Configure structured logs, metrics, distributed traces, dashboards, and alerts.
9. Connect catalog, deployment metadata, and observability via a stable service identity.
10. Validate the golden path using a sample service and failure scenarios.
11. Measure initialization time, pipeline success, time-to-first-deploy, and self-service capability.
12. Plan versioning, maintenance, upgrades, and deprecation for the golden path.

## 1. Context and deliverables

You are a member of platform engineering. Application teams currently create services in inconsistent ways:
- Repositories lack owner/domain metadata.
- Pipelines vary across teams.
- Some services lack security scans or artifact provenance.
- Health checks and resource requests are inconsistent.
- Logs lack correlation context.
- There are no dashboards or alert owners.
- Runbooks are written only after a production incident.

This lab builds a golden path for an HTTP service named `orders-api`. The sample service has a simulated order query endpoint, health/readiness endpoints, and a metrics endpoint. The golden path provides a standardized skeleton while allowing teams to extend business logic within published boundaries.

### 1.1. What is a golden path?

A golden path is a supported and verified route:

| Component | Required outcome |
| --- | --- |
| Template | Generates source, tests, metadata, docs, and config |
| Catalog | Service name, owner, domain, lifecycle, dependencies |
| Pipeline | Validate, test, scan, package, publish, deploy, verify |
| Guardrails | Security, resource, identity, and operational defaults |
| Documentation | Getting started, configuration, troubleshooting, runbook |
| Observability | Logs, metrics, traces, dashboards, and alerts |
| Support | Owner, support route, and escalation |
| Lifecycle | Versioning, upgrades, deprecation, and feedback |

A template merely initializes a repository. A golden path must also ensure the project builds, the pipeline enforces the same contract, runtime applies policies, the service appears in the catalog, telemetry is collected, and developers know how to operate it.

## 2. Target architecture

~~~mermaid
flowchart LR
    DEV["Developer"] --> PORTAL["IDP portal / catalog"]
    PORTAL --> TEMPLATE["Golden path template"]
    TEMPLATE --> REPO["Generated repository"]
    REPO --> CI["CI pipeline"]
    CI --> CHECKS["Tests and security checks"]
    CHECKS --> REG["Artifact registry"]
    REG --> CD["Deployment workflow"]
    CD --> CLUSTER["Runtime / Kubernetes"]
    CLUSTER --> APP["orders-api"]
    APP --> OTEL["OpenTelemetry collector"]
    OTEL --> OBS["Logs, metrics and traces"]
    REPO --> DOCS["README and runbooks"]
    APP --> CATALOG["Service metadata"]
    OBS --> DASH["Dashboards and alerts"]
    CATALOG --> SUPPORT["Owner and support route"]
    DASH --> SUPPORT
~~~

### 2.1. Developer journey

1. Developer selects the `http-service` template.
2. Enters service name, owner, domain, runtime, and criticality.
3. Template generates the repository and metadata.
4. Developer runs local checks and pushes code.
5. Pipeline tests, scans, builds, and publishes the image.
6. Deployment workflow deploys to the development environment.
7. Smoke tests confirm the service is ready.
8. Service is registered in the catalog.
9. Logs/metrics/traces appear in the observability backend.
10. Developer uses docs/runbook and support routes to operate the service.

## 3. Scope, assumptions, and prerequisites

### 3.1. Scope

The lab focuses on a stateless HTTP service. It does not deploy a real business database and does not use production data. It can run locally via containers or deploy to a Kubernetes sandbox.

### 3.2. Prerequisites

| Group | Requirement |
| --- | --- |
| Source control | Git repository and permission to create branches/repositories |
| Runtime | Platform-supported Node.js LTS |
| Container | Docker or OCI-compatible builder |
| Cluster | Kubernetes namespace/sandbox if practicing deployment |
| CI/CD | Runner with repository read and artifact publish permissions |
| Registry | Test container registry |
| Observability | OTLP endpoint or local collector/backend |
| Access | Non-production identity/role under least privilege |
| Knowledge | Organization's catalog, template, and support route conventions |

Check tool versions against platform documentation before starting. Do not install runtime/CLI versions outside the supported matrix.

### 3.3. Sample environment variables

~~~bash
export SERVICE_NAME="orders-api"
export SERVICE_OWNER="team-commerce"
export SERVICE_DOMAIN="commerce"
export SERVICE_ENV="development"
export IMAGE_REGISTRY="registry.example.internal"
export OTEL_EXPORTER_OTLP_ENDPOINT="http://otel-collector.observability.svc:4317"
~~~

On Windows PowerShell, use equivalent commands to set environment variables. Do not commit environment values containing tokens/passwords.

### 3.4. Safety rules

- Use sandbox/non-production only.
- Do not use production credentials or customer data.
- Do not grant cluster-admin to pipelines.
- Do not hardcode secrets in templates, pipelines, or docs.
- Do not publish images using the `latest` tag as the sole identifier.
- Every resource must have an owner, environment, and cleanup path.
- If permissions are missing, stop at that step and ask the platform owner to grant the minimum role.

## 4. Step 1 — Define the golden path contract

Before creating files, describe the contract shared by consumers and the platform.

### 4.1. Inputs

| Input | Example | Validation |
| --- | --- | --- |
| Service name | orders-api | Lowercase, DNS-safe, unique |
| Owner | team-commerce | Present in ownership registry |
| Domain | commerce | Present in domain catalog |
| Runtime | node | Within supported matrix |
| Runtime version | 22 | Platform-supported version |
| Criticality | standard | Catalog enum |
| Exposure | internal | Policy-permitted option |
| Repository | URL created by scaffolder | Belongs to approved source control |

### 4.2. Outputs

- Created repository.
- Valid service catalog descriptor.
- Runnable build/test commands.
- Container image with an immutable digest.
- Pipeline with tests, scans, and deployment gates.
- Runtime manifests with resource/security defaults.
- Logs/metrics/traces carrying service identity.
- README/runbook with owner and support route.
- Cleanup instructions.

### 4.3. Acceptance criteria

The golden path succeeds when a new developer can:
- Create a service from the template without copying an old repository.
- Build and test using published commands.
- Push changes so the pipeline runs.
- Clearly see why a pipeline fails.
- Deploy to the sandbox via an authorized workflow.
- Confirm health/readiness.
- Find the service in the catalog.
- Find dashboards and owners.
- Perform safe cleanup.

### 4.4. Sample contract

~~~markdown
# Golden path contract: http-service

## Audience
Application teams creating stateless HTTP services.

## Supported runtime
Node.js versions approved by the platform runtime matrix.

## Required inputs
serviceName, owner, domain, runtimeVersion, criticality.

## Generated outputs
Source, tests, container build, catalog metadata, pipeline,
deployment defaults, docs and observability configuration.

## Required gates
Lint, unit tests, dependency/security checks, image scan,
policy validation and deployment smoke test.

## Operational requirements
Health/readiness, resource requests/limits, structured logs,
metrics, traces, owner, support route and runbook.

## Lifecycle
Versioned template, upgrade guide, support policy and deprecation notice.
~~~

This is a sample contract. Add platform-specific requirements before releasing a shared template.

## 5. Step 2 — Design the repository structure

~~~text
orders-api/
  src/
    server.js
    routes/
      orders.js
  tests/
    health.test.js
  deploy/
    base/
      deployment.yaml
      service.yaml
    overlays/
      development/
        kustomization.yaml
  catalog/
    service.yaml
  pipeline/
    pipeline.yaml
  observability/
    dashboard.json
    alerts.yaml
    otel-collector.yaml
  docs/
    operations.md
    troubleshooting.md
  Dockerfile
  package.json
  package-lock.json
  .dockerignore
  .gitignore
  README.md
  CHANGELOG.md
~~~

### 5.1. Directory roles

- `src/`: business code.
- `tests/`: automated verification.
- `deploy/`: declarative runtime configuration.
- `catalog/`: service ownership and dependency metadata.
- `pipeline/`: build/release contract.
- `observability/`: telemetry and alert configuration.
- `docs/`: operational and troubleshooting content.
- Root files: dependencies, container, contribution, and lifecycle.

### 5.2. Repository conventions

- Consistent filenames.
- Config contains no secrets.
- Environment-specific values separated from base.
- Generated files include provenance/template version.
- Consumer changes distinguished from generated defaults.
- Upgrade path provided when template version changes.

## 6. Step 3 — Create template metadata and input schema

The template describes inputs, defaults, validation, generated files, and owner.

### 6.1. Sample template descriptor

~~~yaml
apiVersion: platform.example.org/v1
kind: SoftwareTemplate
metadata:
  name: http-service
  title: Standard HTTP service
  owner: platform-engineering
  version: "1.0.0"
spec:
  description: "Create a supported stateless HTTP service."
  support:
    lifecycle: supported
    documentation: "/docs/golden-path/http-service"
    contactRef: "platform-developer-support"
  inputs:
    serviceName:
      type: string
      required: true
      pattern: "^[a-z][a-z0-9-]{2,40}$"
    owner:
      type: catalog-entity
      required: true
    domain:
      type: catalog-domain
      required: true
    runtimeVersion:
      type: enum
      values: ["22"]
      default: "22"
    criticality:
      type: enum
      values: [standard, critical]
      default: standard
  outputs:
    - repositoryUrl
    - catalogEntityRef
    - pipelineUrl
    - documentationUrl
~~~

This is an illustrative schema for the scaffolder. Map it to the actual schema of your portal/templating engine; do not assume all IDPs share the same format.

### 6.2. Input validation

- Service name must be unique within the namespace/domain.
- Owner must be a valid team/entity.
- Runtime version must be in the supported matrix.
- Criticality must align with the support profile.
- Exposure accepts only policy-permitted options.
- Resource profile must fit within quota.
- Do not let templates accept passwords/tokens as ordinary inputs.

### 6.3. Defaults and overrides

Defaults should be safe:
- Non-root container.
- Read-only filesystem when supported by the app.
- Resource requests/limits.
- Liveness/readiness probes.
- Internal exposure.
- Structured logs.
- Telemetry identity.
- Least-privilege service account.

Overrides require schemas, validation, policy checks, documentation, and audits if they alter security-sensitive fields.

## 7. Step 4 — Generate service catalog metadata

### 7.1. Sample descriptor

~~~yaml
apiVersion: platform.example.org/v1
kind: Service
metadata:
  name: orders-api
  title: Orders API
  description: "Internal order management API."
  owner: team-commerce
  domain: commerce
  lifecycle: experimental
  criticality: standard
  tags:
    - http
    - nodejs
    - golden-path
spec:
  runtime:
    name: nodejs
    version: "22"
  repository:
    url: "https://git.example.internal/commerce/orders-api"
  support:
    contactRef: team-commerce-support
    runbook: "docs/operations.md"
  observability:
    serviceName: orders-api
    dashboard: "observability/dashboard.json"
  deployment:
    environments:
      - development
  dependencies: []
~~~

### 7.2. Metadata rules

- Owner is a team identifier, not an individual's name.
- Lifecycle distinguishes experimental, production, and deprecated per the catalog contract.
- Criticality matches support expectations.
- Contact reference points to a verified route.
- Dependency references use stable IDs.
- Do not place unnecessary secrets/tokens/private endpoints in the catalog.

### 7.3. Catalog validation

The pipeline or registration workflow must verify:
- Valid schema.
- Owner exists.
- Domain is valid.
- Repository is accessible.
- Contact route exists.
- Runbook path exists.
- Service name is not duplicated.
- Lifecycle and criticality are supported values.

## 8. Step 5 — Create the application skeleton and health endpoints

The example uses Node.js with Express. Dependency versions must be pinned with a lockfile and chosen from the supported runtime matrix.

### 8.1. Package manifest

~~~json
{
  "name": "orders-api",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "start": "node src/server.js",
    "dev": "node --watch src/server.js",
    "lint": "eslint src tests",
    "test": "node --test",
    "build": "node --check src/server.js"
  },
  "dependencies": {
    "express": "<approved-version>",
    "prom-client": "<approved-version>"
  },
  "devDependencies": {
    "eslint": "<approved-version>",
    "supertest": "<approved-version>"
  }
}
~~~

Strings like `approved-version` are placeholders. When creating a real repository, replace them with platform-approved versions and commit the lockfile.

### 8.2. Sample server source

~~~javascript
const express = require("express");
const client = require("prom-client");

const app = express();
const register = new client.Registry();

client.collectDefaultMetrics({ register });

const requests = new client.Counter({
  name: "http_server_requests_total",
  help: "Total HTTP requests handled by the service.",
  labelNames: ["method", "route", "status_code"],
  registers: [register],
});

const duration = new client.Histogram({
  name: "http_server_request_duration_seconds",
  help: "HTTP request duration in seconds.",
  labelNames: ["method", "route"],
  buckets: [0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 5],
  registers: [register],
});

app.use(express.json());

app.use((req, res, next) => {
  const startedAt = process.hrtime.bigint();
  res.on("finish", () => {
    const route = req.route?.path ||
      (req.path === "/healthz" || req.path === "/readyz" ? req.path : "unmatched");
    requests.inc({
      method: req.method,
      route,
      status_code: String(res.statusCode),
    });
    const elapsed = Number(process.hrtime.bigint() - startedAt) / 1e9;
    duration.observe({ method: req.method, route }, elapsed);
  });
  next();
});

app.get("/healthz", (_req, res) => {
  res.status(200).json({ status: "alive" });
});

app.get("/readyz", async (_req, res) => {
  // In a real service, check critical dependencies with a bounded timeout.
  res.status(200).json({ status: "ready" });
});

app.get("/metrics", async (_req, res) => {
  res.set("Content-Type", register.contentType);
  res.end(await register.metrics());
});

app.get("/v1/orders", (_req, res) => {
  res.status(200).json({ items: [] });
});

const port = Number(process.env.PORT || 8080);
module.exports = app;

if (require.main === module) {
  app.listen(port, "0.0.0.0", () => {
    console.log(JSON.stringify({
      level: "info",
      event: "service_started",
      service: process.env.OTEL_SERVICE_NAME || "orders-api",
      port,
      environment: process.env.SERVICE_ENV || "development",
    }));
  });
}
~~~

### 8.3. Observability implementation notes

- Route labels must have low cardinality; never use raw URLs containing order IDs or customer IDs.
- Do not log authorization headers, cookies, tokens, or sensitive payloads.
- Production readiness checks must verify critical dependencies with bounded timeouts.
- Liveness only reflects whether the process is alive; do not use a dependency outage to continuously restart all pods.
- Tracing can be provided via the platform's standard OpenTelemetry SDK/auto-instrumentation. Enable trace context propagation and verify traces appear on the backend.
- Service names must stay consistent across catalog, logs, metrics, and traces.

### 8.4. Health contract tests

~~~javascript
const test = require("node:test");
const assert = require("node:assert/strict");
const request = require("supertest");
const app = require("../src/server");

test("health endpoint contract returns alive", async () => {
  const response = await request(app).get("/healthz");
  assert.equal(response.status, 200);
  const body = await response.json();
  assert.equal(body.status, "alive");
});

test("readiness endpoint contract returns ready", async () => {
  const response = await request(app).get("/readyz");
  assert.equal(response.status, 200);
  const body = await response.json();
  assert.equal(body.status, "ready");
});
~~~

The tests import `app` directly via Supertest so there is no need to open a port or call a production endpoint. Keep server startup inside the entry point check so the test runner does not spawn unintended listeners.

## 9. Step 6 — Package the container securely

### 9.1. Sample Dockerfile

~~~dockerfile
FROM node:22-alpine AS dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

FROM node:22-alpine AS runtime
ENV NODE_ENV=production
WORKDIR /app
COPY --from=dependencies /app/node_modules ./node_modules
COPY package.json ./
COPY src ./src
USER node
EXPOSE 8080
CMD ["node", "src/server.js"]
~~~

### 9.2. Docker ignore

~~~text
.git
node_modules
coverage
.env
.env.*
*.log
docs
tests
~~~

### 9.3. Container acceptance

- Base image is in the approved image catalog.
- Image is scanned.
- Container runs non-root.
- Contains no credentials.
- Dependency lockfile is used.
- Image is published by immutable digest.
- SBOM/provenance is generated per platform policy.
- Runtime filesystem/privileges are restricted.

Tags can change. Deployment records need the image digest, commit SHA, pipeline run ID, and template version.

## 10. Step 7 — Design the pipeline contract

The pipeline executes the same verification sequence for every repository created from the golden path.

### 10.1. Pipeline stages

| Stage | Goal | Output |
| --- | --- | --- |
| Validate | Schema, formatting, metadata | Validation report |
| Lint | Coding conventions | Lint result |
| Test | Unit/contract tests | Test report |
| Security | Dependency, secret, source scans | Findings |
| Build | OCI image | Image |
| Package checks | Image scan, SBOM, provenance | Attestations |
| Publish | Push immutable artifact | Digest |
| Deploy dev | Deploy sandbox | Deployment revision |
| Smoke | Health/readiness/business smoke | Verification report |
| Promote | Approval and progressive rollout | Release record |

### 10.2. Illustrative pipeline YAML

This is a neutral stage model describing the contract. Map tasks to your actual CI engine; pin tool/action versions and use protected variables.

~~~yaml
pipeline:
  name: golden-path-http-service
  triggers:
    - pull-request
    - main-branch
    - approved-release
  context:
    serviceMetadata: catalog/service.yaml
    templateVersion: template.lock
  stages:
    - name: validate
      required: true
      tasks:
        - validate-catalog-schema
        - validate-deployment-manifests
        - check-required-docs
    - name: quality
      required: true
      tasks:
        - install-from-lockfile
        - lint
        - unit-tests
        - contract-tests
    - name: security
      required: true
      tasks:
        - secret-scan
        - dependency-scan
        - source-scan
    - name: package
      required: true
      tasks:
        - build-oci-image
        - image-scan
        - generate-sbom
        - generate-provenance
    - name: publish
      required: true
      outputs:
        - immutable-image-digest
    - name: deploy-development
      required: true
      inputs:
        - immutable-image-digest
      tasks:
        - policy-check
        - deploy
        - smoke-test
    - name: promote
      required: false
      approval:
        owner: service-owner
      tasks:
        - deploy-approved-environment
        - verify-slo-and-health
~~~

### 10.3. Pipeline permissions

- Pull request validation has no production secrets.
- Build jobs only have permission to push to approved registries when needed.
- Deployment identity only has permissions on the corresponding namespace/environment.
- Promotion uses protected approvals.
- Secret scanning and policy failures cannot be bypassed via a default path.
- Privileged operations have audit records.

### 10.4. Pipeline failure behavior

The pipeline must:
- Stop at any failed required gate.
- Display the step, error code, and remediation.
- Retain logs/artifacts per retention policy.
- Not publish artifacts if a security gate fails.
- Not deploy if the image digest is undetermined.
- Not mark a release successful before smoke/rollout verification.

~~~mermaid
flowchart TD
    A["Commit or pull request"] --> B["Validate metadata and manifests"]
    B --> C["Lint and run tests"]
    C --> D["Secret and dependency scans"]
    D --> E["Build image and generate SBOM"]
    E --> F["Image policy and provenance checks"]
    F --> G["Publish immutable digest"]
    G --> H["Deploy development"]
    H --> I["Smoke and readiness verification"]
    I --> J{"Required gates pass?"}
    J -->|Yes| K["Approval and promotion"]
    J -->|No| L["Stop, report evidence and remediation"]
~~~

## 11. Step 8 — Deployment and runtime guardrails

### 11.1. Sample Kubernetes Deployment

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/part-of: commerce
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
        app.kubernetes.io/part-of: commerce
      annotations:
        instrumentation.opentelemetry.io/inject-nodejs: "true"
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: orders-api
          image: registry.example.internal/commerce/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: PORT
              value: "8080"
            - name: SERVICE_ENV
              value: development
            - name: OTEL_SERVICE_NAME
              value: orders-api
            - name: OTEL_EXPORTER_OTLP_ENDPOINT
              value: http://otel-collector.observability.svc:4317
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
~~~

The OpenTelemetry injection annotation only takes effect if the cluster has OpenTelemetry Operator/instrumentation installed and configured. If the platform uses another agent or SDK, adjust according to the runtime contract.

### 11.2. Guardrails

- Images use digests or immutable references.
- Service accounts have no excessive permissions.
- Non-root and seccomp.
- No privilege escalation.
- Drop unnecessary Linux capabilities.
- Resource requests/limits.
- Appropriate startup/liveness/readiness probes.
- Secrets fetched from approved secret managers.
- Internal network exposure by default.
- Required owner/domain/environment labels.
- Quota and policy validated before deployment.

### 11.3. Service exposure

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Do not create public LoadBalancers by default. External exposure requires corresponding ingress/gateway policies, authentication, TLS, rate limits, and approval.

## 12. Step 9 — Configure observability

The golden path provides a baseline so a new service has telemetry immediately upon deployment.

### 12.1. Three primary signals

| Signal | Question answered | Example |
| --- | --- | --- |
| Logs | What happened? | Request rejected, dependency error |
| Metrics | How is health/state changing? | Request rate, latency, error ratio |
| Traces | Which components did a request traverse? | API → service → database |
| Events | Were there any operational changes? | Deployment, scale, policy decision |

### 12.2. Resource attributes

At minimum, include:
- `service.name`
- `service.version`
- `deployment.environment.name`
- `service.namespace` or domain/team attribute per convention
- `k8s.namespace.name`
- `k8s.deployment.name`
- `cloud.region` if allowed by policy

Use stable values. Never use user ID, order ID, or request ID as metric labels.

~~~mermaid
flowchart LR
    APP["Application instrumentation"] --> LOGS["Structured logs"]
    APP --> METRICS["Metrics endpoint"]
    APP --> TRACES["OTLP traces"]
    LOGS --> COLLECTOR["Collector / agent"]
    METRICS --> COLLECTOR
    TRACES --> COLLECTOR
    COLLECTOR --> BACKEND["Telemetry backend"]
    BACKEND --> DASH["Dashboards and SLOs"]
    BACKEND --> ALERT["Actionable alerts"]
    ALERT --> OWNER["Service owner and runbook"]
~~~

### 12.3. Illustrative OpenTelemetry Collector config

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
  batch:
    timeout: 5s
    send_batch_size: 1024
  resource:
    attributes:
      - key: deployment.environment.name
        value: development
        action: upsert

exporters:
  otlp/central:
    endpoint: ${env:OTEL_BACKEND_ENDPOINT}
    headers:
      authorization: ${env:OTEL_BACKEND_AUTH_HEADER}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource, batch]
      exporters: [otlp/central]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, resource, batch]
      exporters: [otlp/central]
~~~

This is an illustrative configuration using OpenTelemetry Collector environment expansion. The Collector distribution must contain the corresponding exporters; configure TLS/authentication and secret injection according to platform security policy. Supply the two environment variables from a secret provider/runtime injection rather than committing real tokens or headers to YAML.

### 12.4. Metrics baseline

- `http_server_requests_total`
- `http_server_request_duration_seconds`
- Process/runtime metrics.
- Request error ratio.
- Dependency request latency/errors.
- Readiness state.
- Queue depth if the service handles async work.
- Deployment/restart events.

Choose histogram buckets suited to latency objectives and avoid high-cardinality labels.

### 12.5. Dashboard baseline

A dashboard for a new service should include:
- Request rate.
- Error rate.
- p50/p95/p99 latency.
- Saturation (CPU/memory).
- Pod restarts.
- Availability/readiness.
- Dependency latency/errors.
- Deployment markers.
- SLO/error budget view.

### 12.6. Alert baseline

Alerts must be actionable, with severity, owner, runbook, and route.

| Alert | Illustrative condition | Action |
| --- | --- | --- |
| High error ratio | 5xx ratio exceeds threshold over continuous window | Check release/dependencies |
| High latency | p95 exceeds service objective | Check saturation/dependencies |
| Unavailable | No ready endpoints | Check rollout/probes |
| Restart loop | Restart rate continuously rising | Check logs and resource limits |
| Telemetry missing | No samples within expected period | Check instrumentation/exporter |

Actual thresholds must match traffic, SLOs, and criticality; do not use example thresholds as production defaults.

## 13. Step 10 — Write documentation and runbook in the template

### 13.1. README structure

~~~markdown
# orders-api

## What this service does
## Owner and support
## Getting started
## Local development
## Configuration
## Build and test
## Deploy through the golden path
## Health and observability
## Security and data handling
## Dependencies
## Troubleshooting
## Decommission
## Template version and upgrade
~~~

### 13.2. Documentation must answer

- Who owns the service?
- What problem does the service solve?
- How is it run locally?
- What are the required environment variables?
- What are the pipeline stages and gates?
- Which environments does it deploy to?
- Where are dashboards and logs?
- Who do alerts route to?
- How do you roll back?
- How do you delete resources and decommission?
- How do you upgrade the template?

### 13.3. Sample runbook

~~~markdown
# orders-api operations

## Owner and support
Owner: team-commerce
Support: team-commerce-support
Runbook owner: team-commerce

## Symptoms
- /readyz returns non-200
- 5xx ratio increases
- p95 latency exceeds service objective

## Safe diagnostics
1. Check deployment status and recent release.
2. Check pod readiness and restart events.
3. Inspect sanitized application logs.
4. Check dependency health and network policy.
5. Compare dashboard before/after deployment.

## Mitigation
- Follow the approved rollback workflow if a release caused impact.
- Do not delete persistent data or bypass security policy.
- Escalate shared infrastructure failures to the published support route.

## Verification
- Ready endpoints are available.
- Error and latency signals return to expected range.
- A representative request succeeds.

## Last reviewed
Set by the service owner during release.
~~~

### 13.4. Docs quality gate

- README exists.
- Owner/support route is valid.
- Commands match the runtime.
- Environment variables are documented.
- Runbook includes safe diagnostics and escalation.
- Links work.
- No secrets or production data.
- Template version/upgrade path is visible.

## 14. Step 11 — Connect template, pipeline, docs, and observability

Components must use the same service identity.

| Contract field | Template | Pipeline | Runtime | Docs/Observability |
| --- | --- | --- | --- | --- |
| Service name | Input | Build metadata | OTEL_SERVICE_NAME/labels | Dashboard and logs |
| Owner | Catalog descriptor | Required check | Ownership label | Support route |
| Domain | Catalog input | Validation | part-of label | Catalog grouping |
| Version | Generated metadata | Commit/image tag | Image digest/version | Release notes |
| Environment | Default/overlay | Deployment target | Resource attributes | Dashboard filters |
| Contact | Catalog reference | Validation | Alert routing metadata | README/runbook |
| Template version | Generated marker | Pipeline metadata | Deployment annotation | Upgrade guide |

### 14.1. Stable identity

Use a consistent service ID across catalog, repository, pipeline, image labels, Kubernetes labels, logs/metrics/traces, dashboards, alerts, and runbooks. Avoid letting each subsystem invent a different name.

### 14.2. Traceability

From a production alert, an operator must be able to trace:
- Service owner.
- Current deployment.
- Image digest.
- Source commit.
- Pipeline run.
- Template version.
- Recent changes.
- Runbook.
- Support route.

## 15. Step 12 — Execute the lab in order

### Task A — Create project from template

1. Open the portal or sandbox scaffolder.
2. Select `http-service`.
3. Enter `orders-api`, owner `team-commerce`, domain `commerce`.
4. Select a supported runtime version.
5. Select criticality appropriate for the lab environment.
6. Generate the repository.
7. Confirm catalog metadata and template version were created.
8. Verify owner/contact references.

**Expected result:** Repository contains source, tests, deployment, pipeline, docs, and observability directories.

### Task B — Run local validation

Inside the repository:

~~~bash
npm ci
npm run lint
npm test
npm run build
~~~

If the template uses a different package manager/runtime, use the commands published in the generated README.

**Expected result:** Dependency install, lint, tests, and syntax/build checks all pass. If the test harness requires a server, run the test server fixture per the README.

### Task C — Build container

~~~bash
docker build -t orders-api:lab .
docker run --rm -p 8080:8080 -e SERVICE_ENV=development orders-api:lab
~~~

In another terminal:

~~~bash
curl -i http://localhost:8080/healthz
curl -i http://localhost:8080/readyz
curl -i http://localhost:8080/v1/orders
curl -i http://localhost:8080/metrics
~~~

**Expected result:** Health/readiness return HTTP 200, sample endpoint returns JSON, and metrics endpoint returns Prometheus exposition format.

### Task D — Push code and run pipeline

1. Push the branch to source control.
2. Open the automatically triggered pipeline run.
3. Check the validate/catalog stage.
4. Check lint and tests.
5. Check secret/dependency/source scans.
6. Check image build and SBOM/provenance.
7. Confirm the image digest is published.
8. Confirm pull requests do not have production deployment permission.

**Expected result:** Pipeline reports per-stage results, an immutable artifact reference, and links to test/security reports.

### Task E — Deploy to development

1. Choose the `development` environment in the deployment workflow.
2. Check namespace/quota and policy validation.
3. Deploy the image by digest.
4. Check rollout status.
5. Check pod readiness and service endpoints.
6. Run smoke tests.
7. Record the deployment revision in the catalog or deployment metadata.

**Expected result:** Workload is ready and deployment record points to commit, pipeline run, and image digest.

### Task F — Verify observability

1. Generate several requests to the orders endpoint.
2. Open logs and search for `service.name=orders-api`.
3. Open metrics and search for `http_server_requests_total`.
4. Confirm the latency histogram has samples.
5. Check traces if platform instrumentation is enabled.
6. Open the dashboard filtered by service/environment.
7. Confirm alert owner/runbook are attached.
8. Verify no high-cardinality identifiers or secrets appear in telemetry.

**Expected result:** Logs, metrics, and traces carry the same service identity and environment context.

### Task G — Verify documentation and support

1. Open the service catalog entry.
2. Follow the README/runbook link.
3. Confirm owner and contact route.
4. Check template version and upgrade instructions.
5. Try finding troubleshooting for a readiness failure.
6. Check decommission instructions.

**Expected result:** Developers can find instructions and the right support route themselves without asking the template author.

## 16. Step 13 — Failure injection and troubleshooting

Inject failures only in local/sandbox environments. Never induce intentional errors in production.

### 16.1. Scenario 1 — Missing owner metadata

**Action:** Remove `owner` from the catalog descriptor and run validation.

**Expected behavior:**
- Catalog validation fails.
- Pipeline points out the missing field.
- Artifact is not published/deployed per policy.
- Documentation explains how to fix the owner reference.

### 16.2. Scenario 2 — Failing test

**Action:** Change the expected response of a health contract test.

**Expected behavior:**
- Test stage fails.
- Pipeline stops before publish.
- Test report pinpoints the assertion.
- No new deployment occurs.

### 16.3. Scenario 3 — Non-compliant image

**Action:** Use a test image without an approved base/provenance in the sandbox.

**Expected behavior:**
- Image/policy scan reports findings.
- Artifact is not promoted.
- An approved remediation or exception route exists.
- Gate is not bypassed by manually editing pipeline state.

### 16.4. Scenario 4 — Readiness failure

**Action:** In a local test, change the readiness handler to return HTTP 503.

**Expected behavior:**
- Workload is not marked ready.
- Smoke/rollout verification fails.
- Dashboard shows unavailable/readiness signals.
- Runbook points to checking logs, deployment, and dependencies.

### 16.5. Scenario 5 — Wrong telemetry endpoint

**Action:** Set an unreachable OTLP endpoint in the sandbox.

**Expected behavior:**
- Application does not crash simply because the telemetry backend is unavailable.
- Collector/exporter logs show delivery failures.
- Telemetry-missing alert triggers per policy.
- Developer docs explain how to check endpoint/network/auth.

### 16.6. Scenario 6 — Stale contact route

**Action:** Use a non-existent contact reference in a catalog test.

**Expected behavior:**
- Metadata validation warns/fails according to severity.
- Service is not marked production-ready when required support routes are missing.
- Owner is directed to fix the source of truth.

### 16.7. Troubleshooting matrix

| Symptom | First check | Typical owner |
| --- | --- | --- |
| Template generation fails | Input schema, scaffolder logs | Template maintainer |
| Catalog registration fails | Owner/domain/schema | Catalog capability owner |
| Pipeline cannot clone | SCM permissions/webhook | Source control integration owner |
| Dependency install fails | Lockfile/registry/network | Application or build platform |
| Image push denied | Registry identity/scope | Registry/integration owner |
| Policy validation fails | Rule ID, metadata, image provenance | Policy/platform owner |
| Pod ImagePullBackOff | Image digest/registry access | Runtime/infrastructure |
| Pod CrashLoopBackOff | Container logs/config/probes | Application owner |
| No metrics | Scrape target/endpoint/labels | Observability owner |
| No traces | SDK/collector endpoint/propagation | Application/observability owner |
| Alert not routed | Service owner/contact/on-call metadata | Service owner/support platform |

## 17. Step 14 — Evaluate developer experience and golden path quality

### 17.1. Developer journey metrics

- Time from template selection to repository created.
- Time to first successful local test.
- Time to first successful deployment.
- Number of manual handoffs.
- Number of required support contacts.
- Percentage of generated repositories passing first pipeline.
- Percentage of developers finding docs without support.
- Satisfaction after onboarding.

### 17.2. Platform quality metrics

- Template generation success rate.
- Pipeline success rate by stage.
- Mean time to diagnose pipeline failures.
- Deployment success/change failure rate.
- Policy false-positive rate.
- Time to remediate policy findings.
- Telemetry coverage.
- Services with owner/runbook/contact.
- Template upgrade adoption.

### 17.3. Observability coverage

Evaluate each service individually:
- Logs structured and searchable.
- Metrics available.
- Traces propagated.
- Dashboard linked.
- Alerts actionable.
- SLO defined.
- Owner and runbook attached.

Do not use a single overall score to hide missing critical alerts or owners. Surface each capability and severity.

### 17.4. Baseline and targets

Measure before rolling out the golden path, then set targets based on current state. Lab acceptance:
- Generated repository passes required checks.
- First development deployment requires no manual infrastructure ticket.
- Health/readiness and metrics are built in.
- Catalog has owner and support route.
- Runbook includes troubleshooting and cleanup.
- Pipeline artifact is traceable to commit, image digest, and deployment.

These are lab goals, not organization-wide benchmarks.

## 18. Step 15 — Versioning and maintenance

A golden path is a maintained product, not a sample repository generated once and forgotten.

### 18.1. Component versions

- Template version.
- Pipeline contract version.
- Runtime/base image version.
- Deployment module version.
- Observability package/version.
- Policy bundle version.
- Documentation version.

### 18.2. Upgrade strategy

- Record template version in generated repositories.
- Provide release notes and migration guides.
- Distinguish generated files from consumer-owned files.
- Support controlled updates.
- Test upgrades on representative sample services.
- Canary template releases with pilot consumers.
- Provide a deprecation window.
- Track adoption and failed upgrades.

### 18.3. Ownership

| Asset | Owner |
| --- | --- |
| Template/scaffolder | Template capability owner |
| Pipeline reusable components | Build/deploy platform owner |
| Runtime baseline | Runtime/infrastructure owner |
| Policy bundle | Security/policy owner |
| Docs/runbook baseline | Platform docs/service owner |
| Observability package | Observability capability owner |
| Generated application code | Consumer application team |

### 18.4. Feedback loop

Collect feedback from template generation errors, pipeline stage failures, support tickets, developer interviews, zero-result searches, observability gaps, incident actions, and upgrade adoption. Every change needs an owner, rationale, compatibility impact, and release note.

## 19. Clean up and decommission lab resources

Before cleanup:
- Identify namespaces/repositories/images used solely for the lab.
- Verify no workloads or data need to be retained.
- Do not delete shared resources.
- Use owner/environment tags to confirm scope.
- Save evidence needed for the lab exercise.

Clean up in order:
1. Scale down/delete lab deployment.
2. Delete lab service/ingress if created.
3. Delete namespace if it is strictly dedicated to the lab and permitted.
4. Delete test registry tags/images per retention policy.
5. Delete temporary secrets/identities issued for the lab.
6. Delete sandbox resources created via the provisioning workflow.
7. Retain source repository if needed for a portfolio; if deleting, follow repository retention.
8. Confirm no billable resources remain.
9. Confirm catalog lifecycle transitions to archived/retired if a real service record was created.

Do not delete shared databases, namespaces, identities, or registries based solely on similar names. If you lack permission to clean up, hand it to the resource owner via the standard workflow.

## 20. Acceptance checklist

| Category | Pass criterion | Evidence |
| --- | --- | --- |
| Template | Input validation and defaults work | Generated repository |
| Catalog | Owner/domain/lifecycle/support metadata valid | Catalog validation |
| Application | Health/readiness/business endpoints work | HTTP responses |
| Tests | Lint/unit/contract tests pass | Test report |
| Container | Non-root, scan passes, digest immutable | Image scan/metadata |
| Pipeline | Required stages and gates work | Pipeline run |
| Deployment | Sandbox rollout succeeds | Deployment revision |
| Policy | Resource/security defaults enforced | Policy report |
| Documentation | README/runbook/troubleshooting complete | Docs review |
| Logs | Structured logs carry service identity | Log query |
| Metrics | Request/error/latency metrics have samples | Metrics query |
| Traces | Trace context reaches backend if enabled | Trace view |
| Dashboard | Service/environment filters work | Dashboard link |
| Alerts | Owner, severity, runbook, and route attached | Alert config |
| Traceability | Commit → pipeline → image digest → deployment | Release record |
| Cleanup | Lab resources cleaned up within scope | Resource inventory |

## 21. Lab evaluation rubric

| Level | Description |
| --- | --- |
| Basic | Template creates repository; application runs; pipeline lints/tests/builds; README has instructions |
| Satisfactory | Includes catalog metadata, policy gates, image digest, sandbox deployment, health/readiness, metrics, and runbook |
| Good | Includes logs/traces, dashboards/alerts, failure injection, traceability, support route, and cleanup evidence |
| Excellent | Includes template versioning/upgrades, policy simulation, SLOs, developer journey metrics, rollback, and consumer feedback loop |

A lab succeeds not merely because the service runs. The golden path must enable developers to repeat creating, testing, deploying, and operating services predictably.

## 22. Extension exercises

1. Add a template option for worker/event consumers.
2. Add an async job and queue dependency with ownership metadata.
3. Create an OpenAPI contract and contract tests.
4. Integrate workload identity and secret references.
5. Add policy-as-code for public exposure.
6. Add canary rollout and automated rollback.
7. Build an SLO dashboard with availability/latency objectives.
8. Create a scheduled job checking template drift.
9. Build automated template upgrade PRs.
10. Integrate a software catalog dependency graph.
11. Add SBOM/provenance verification prior to promotion.
12. Build a self-service decommission workflow.
13. Measure the onboarding funnel and time-to-first-value.
14. Compare the golden path against a manually created service using identical acceptance criteria.

## 23. Case study: golden path for 20 application teams

**Hypothetical context:** An organization has 20 application teams and three primary runtimes. Before the golden path:
- Every team wrote its own pipeline.
- Only some services had owner metadata.
- Health endpoints were inconsistent.
- Metrics labels differed.
- Security scans were run manually.
- Onboarding a new service took days because multiple tickets were required.

The platform team proposed a golden path for HTTP services, then expanded to workers and event consumers.

### 23.1. Design

- Template generates repository, catalog metadata, tests, Dockerfile, deployment manifests, and docs.
- Pipeline standardizes validate, test, scan, build, publish, deploy, and smoke.
- Guardrails enforce non-root, resource limits, probes, image digests, and least privilege.
- Observability baseline provides logs, metrics, traces, and dashboards.
- Support profile links owner, contact, and runbook.

### 23.2. Pilot

Select three teams:
- One team using a common runtime.
- One team with dependency integrations.
- One newly onboarded team.

Collect time-to-first-deploy, template generation failures, pipeline failure reasons, manual handoffs, docs helpfulness, and observability coverage.

### 23.3. Rollout

- Fix friction from the pilot.
- Publish template version 1.0.
- Announce support scope and upgrade policy.
- Open onboarding cohorts by domain.
- Track adoption and exceptions.
- Deprecate old starter repositories over a migration window.

### 23.4. How is success measured?

- Developers create and deploy services faster on their own.
- New services carry owner/catalog metadata.
- Required pipeline gates run consistently.
- Health/readiness and telemetry are available out of the box.
- Setup support tickets drop.
- Platform team upgrades templates in a controlled manner.
- Consumer teams understand how to override and when exceptions are needed.

Do not declare success based solely on the number of repositories created. Verify that services are actually deployed, observable, and operated by their owners.

## 24. Checklist before publishing a golden path

| Question | Evidence |
| --- | --- |
| Consumers/use cases defined? | User journey and contract |
| Inputs/outputs have schemas? | Template schema |
| Owner/domain/lifecycle validation present? | Catalog checks |
| Generated project builds/tests? | CI result |
| Template version recorded? | Generated metadata |
| Pipeline stages/gates clear? | Pipeline contract |
| Secrets absent from logs/artifacts? | Secret scan |
| Image digest/provenance stored? | Artifact metadata |
| Deployment defaults safe? | Manifest/policy checks |
| Resource requests/limits appropriate? | Runtime review |
| Health/readiness semantics accurate? | Smoke/rollout tests |
| Logs/metrics/traces carry service identity? | Telemetry evidence |
| Dashboards and alerts have owners? | Observability config |
| README/troubleshooting/runbook present? | Docs review |
| Support route verified? | Contact check |
| SLO/support tier aligned? | Service profile |
| Failure scenarios tested? | Lab evidence |
| Rollback/cleanup instructions included? | Runbook |
| Upgrade/deprecation policy clear? | Lifecycle docs |
| Consumer pilot feedback addressed? | Pilot report |
| Adoption metrics have baselines? | DX dashboard |
| Maintainers and capacity committed? | Ownership record |

## 25. Key takeaways

- A golden path is an end-to-end product connecting template, catalog, pipeline, guardrails, documentation, observability, and support.
- Start from the developer journey and contract; define inputs, outputs, defaults, supported scope, and acceptance criteria before scaffolding.
- Templates generate service metadata, tests, deployment configs, docs, and observability baselines; generated code must include versioning and upgrade paths.
- Pipelines verify metadata, lint, tests, security, images, provenance, deployments, and smoke checks; never promote artifacts when a required gate fails.
- Guardrails require least privilege, non-root, resource limits, probes, immutable images, secret references, and internal exposure by default.
- Logs, metrics, and traces use a stable service identity; avoid high-cardinality labels and sensitive data.
- Dashboards/alerts must be actionable, with owners, severities, runbooks, and escalation routes.
- Documentation and examples are part of the deliverable; README, troubleshooting, operations, and decommissioning come straight from the template.
- Traceability links commit, pipeline run, image digest, deployment revision, and catalog entity.
- Failure injection in the sandbox proves gates and runbooks work, not just the happy path.
- Cleanup, versioning, maintenance, and feedback are part of the golden path's lifecycle.
- Measure time-to-first-deploy, first-run success, support handoffs, telemetry coverage, and consumer outcomes; do not use the number of repositories created as the sole metric.

**Self-check question:** A team creates a service from a template and the pipeline reports deployment succeeded, yet the catalog lacks an owner, readiness is unmet, the dashboard has no metrics, and the runbook lacks a support route. How would you fix the golden path contract, template, pipeline gates, observability, and acceptance criteria so this situation cannot recur?
