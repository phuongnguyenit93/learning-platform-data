# Thiết kế golden path gồm template, pipeline, tài liệu và cấu hình quan sát

> **Chương:** Thực hành  
> **Phạm vi module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. IDP kết hợp service catalog, templates, self-service APIs, guardrails, vận hành nền tảng và đo trải nghiệm nhà phát triển.  
> **Mục tiêu lab:** Tạo golden path end-to-end cho một HTTP service mẫu: từ khởi tạo repository bằng template, khai báo metadata/ownership, kiểm tra và phát hành qua pipeline, triển khai vào môi trường thử nghiệm, tới tài liệu sử dụng/vận hành và logs/metrics/traces/alerts.  
> **Lưu ý:** Các file cấu hình dùng namespace và endpoint minh họa. Thay bằng contract, runner, registry, cluster, policy engine và observability backend đã được tổ chức phê duyệt. Không đưa credentials thật vào repository hoặc ví dụ.

## Mục tiêu học tập

Sau lab, bạn có thể:

1. Xác định golden path từ developer journey và contract của platform capability.
2. Chọn service mẫu, prerequisites, inputs, outputs và acceptance criteria.
3. Thiết kế template có metadata, owner, defaults an toàn và extension points.
4. Sinh repository có cấu trúc nhất quán, service catalog metadata và cấu hình runtime.
5. Xây pipeline kiểm tra code, test, scan, build, publish, deploy và verify.
6. Áp dụng guardrails cho identity, secrets, resource limits, probes và image provenance.
7. Viết README, API/config reference, troubleshooting và operational runbook.
8. Cấu hình structured logs, metrics, distributed traces, dashboards và alerts.
9. Kết nối catalog, deployment metadata và observability bằng stable service identity.
10. Kiểm chứng golden path qua service mẫu và failure scenarios.
11. Đo thời gian khởi tạo, pipeline success, time-to-first-deploy và khả năng tự phục vụ.
12. Lập kế hoạch versioning, maintenance, upgrade và deprecation cho golden path.

## 1. Bối cảnh và sản phẩm cần tạo

Bạn là thành viên platform engineering. Các application teams hiện tạo service theo nhiều cách:
- Repository thiếu owner/domain metadata.
- Pipeline khác nhau giữa các nhóm.
- Một số service không có security scan hoặc artifact provenance.
- Health checks và resource requests không thống nhất.
- Logs không có correlation context.
- Không có dashboard hoặc alert owner.
- Runbook chỉ được viết sau production incident.

Lab xây golden path cho HTTP service tên orders-api. Service mẫu có endpoint truy vấn đơn hàng giả lập, health/readiness endpoints và metrics endpoint. Golden path cung cấp bộ khung chuẩn nhưng cho phép team mở rộng business logic trong boundary được công bố.

### 1.1. Golden path là gì?

Golden path là lộ trình có hỗ trợ và được kiểm chứng:

| Thành phần | Kết quả cần có |
| --- | --- |
| Template | Sinh source, tests, metadata, docs và config |
| Catalog | Service name, owner, domain, lifecycle, dependency |
| Pipeline | Validate, test, scan, package, publish, deploy, verify |
| Guardrails | Security, resource, identity và operational defaults |
| Documentation | Getting started, configuration, troubleshooting, runbook |
| Observability | Logs, metrics, traces, dashboards và alerts |
| Support | Owner, support route và escalation |
| Lifecycle | Versioning, upgrade, deprecation và feedback |

Template chỉ khởi tạo repository. Golden path còn phải bảo đảm project build được, pipeline thực hiện cùng contract, runtime có policy, service xuất hiện trong catalog, telemetry được thu thập và developer biết cách vận hành.

## 2. Kiến trúc đích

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

1. Developer chọn template http-service.
2. Nhập service name, owner, domain, runtime và criticality.
3. Template sinh repository và metadata.
4. Developer chạy local checks và push code.
5. Pipeline test, scan, build và publish image.
6. Deployment workflow triển khai vào development environment.
7. Smoke tests xác nhận service sẵn sàng.
8. Service được đăng ký trong catalog.
9. Logs/metrics/traces xuất hiện trên observability backend.
10. Developer dùng docs/runbook và support route để vận hành.

## 3. Phạm vi, giả định và prerequisites

### 3.1. Phạm vi

Lab tập trung vào một service HTTP stateless. Không triển khai business database thật và không dùng production data. Có thể chạy local bằng container hoặc deploy vào sandbox Kubernetes.

### 3.2. Prerequisites

| Nhóm | Yêu cầu |
| --- | --- |
| Source control | Git repository và quyền tạo branch/repository |
| Runtime | Node.js LTS được platform hỗ trợ |
| Container | Docker hoặc OCI-compatible builder |
| Cluster | Namespace/sandbox Kubernetes nếu thực hành deploy |
| CI/CD | Runner có quyền đọc repository và publish artifact |
| Registry | Container registry thử nghiệm |
| Observability | OTLP endpoint hoặc local collector/backend |
| Access | Non-production identity/role theo least privilege |
| Knowledge | Quy ước catalog, template và support route của tổ chức |

Kiểm tra tool versions theo platform documentation trước khi bắt đầu. Không tự cài phiên bản runtime/CLI ngoài supported matrix.

### 3.3. Biến môi trường mẫu

~~~bash
export SERVICE_NAME="orders-api"
export SERVICE_OWNER="team-commerce"
export SERVICE_DOMAIN="commerce"
export SERVICE_ENV="development"
export IMAGE_REGISTRY="registry.example.internal"
export OTEL_EXPORTER_OTLP_ENDPOINT="http://otel-collector.observability.svc:4317"
~~~

Trên Windows PowerShell có thể dùng lệnh đặt biến môi trường tương ứng. Không commit giá trị môi trường chứa token/password.

### 3.4. Quy tắc an toàn

- Chỉ dùng sandbox/non-production.
- Không dùng production credentials hoặc customer data.
- Không cấp cluster-admin cho pipeline.
- Không hardcode secrets trong template, pipeline hoặc docs.
- Không publish image bằng tag latest làm định danh duy nhất.
- Mọi resource phải có owner, environment và cleanup path.
- Nếu thiếu quyền, dừng tại bước đó và yêu cầu platform owner cấp role tối thiểu.

## 4. Bước 1 — Xác định golden path contract

Trước khi tạo file, mô tả contract mà consumer và platform cùng hiểu.

### 4.1. Inputs

| Input | Ví dụ | Validation |
| --- | --- | --- |
| Service name | orders-api | Lowercase, DNS-safe, unique |
| Owner | team-commerce | Có trong ownership registry |
| Domain | commerce | Có trong domain catalog |
| Runtime | node | Nằm trong supported matrix |
| Runtime version | 22 | Version được platform hỗ trợ |
| Criticality | standard | Enum trong catalog |
| Exposure | internal | Option được policy cho phép |
| Repository | URL do scaffolder tạo | Thuộc approved source control |

### 4.2. Outputs

- Repository đã được tạo.
- Service catalog descriptor hợp lệ.
- Build/test commands chạy được.
- Container image có immutable digest.
- Pipeline có test, scan và deployment gate.
- Runtime manifests có resource/security defaults.
- Logs/metrics/traces có service identity.
- README/runbook có owner và support route.
- Cleanup instructions.

### 4.3. Acceptance criteria

Golden path đạt khi developer mới có thể:
- Tạo service từ template mà không copy repository cũ.
- Build và test bằng lệnh được công bố.
- Push thay đổi để pipeline chạy.
- Xem rõ lý do pipeline fail.
- Deploy vào sandbox theo workflow được phép.
- Xác nhận health/readiness.
- Tìm service trong catalog.
- Tìm dashboard và owner.
- Thực hiện cleanup an toàn.

### 4.4. Contract mẫu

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

Đây là contract mẫu. Bổ sung platform-specific requirements trước khi phát hành template dùng chung.

## 5. Bước 2 — Thiết kế cấu trúc repository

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

### 5.1. Vai trò thư mục

- src/: business code.
- tests/: automated verification.
- deploy/: declarative runtime configuration.
- catalog/: service ownership và dependency metadata.
- pipeline/: build/release contract.
- observability/: telemetry và alert configuration.
- docs/: operational và troubleshooting content.
- Root files: dependency, container, contribution và lifecycle.

### 5.2. Repository conventions

- File names nhất quán.
- Config không chứa secret.
- Environment-specific values tách khỏi base.
- Generated files có provenance/template version.
- Consumer changes được phân biệt với generated defaults.
- Có upgrade path khi template version thay đổi.

## 6. Bước 3 — Tạo template metadata và input schema

Template mô tả inputs, defaults, validation, generated files và owner.

### 6.1. Template descriptor mẫu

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

Đây là schema minh họa cho scaffolder. Map sang schema thật của portal/templating engine đang sử dụng; không giả định mọi IDP dùng cùng định dạng.

### 6.2. Input validation

- Service name phải unique trong namespace/domain.
- Owner phải là team/entity hợp lệ.
- Runtime version phải nằm trong supported matrix.
- Criticality phải phù hợp support profile.
- Exposure chỉ nhận option được policy cho phép.
- Resource profile phải nằm trong quota.
- Không cho template nhận password/token làm input thông thường.

### 6.3. Defaults và override

Defaults nên an toàn:
- Non-root container.
- Read-only filesystem khi app hỗ trợ.
- Resource requests/limits.
- Liveness/readiness probes.
- Internal exposure.
- Structured logs.
- Telemetry identity.
- Least-privilege service account.

Override cần schema, validation, policy check, documentation và audit nếu thay đổi security-sensitive fields.

## 7. Bước 4 — Sinh service catalog metadata

### 7.1. Descriptor mẫu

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

- Owner là team identifier, không phải tên cá nhân.
- Lifecycle phân biệt experimental, production và deprecated theo catalog contract.
- Criticality khớp support expectations.
- Contact reference trỏ tới route đã xác minh.
- Dependency references dùng stable IDs.
- Không đưa secret/token/private endpoint không cần thiết vào catalog.

### 7.3. Catalog validation

Pipeline hoặc registration workflow cần kiểm tra:
- Schema hợp lệ.
- Owner tồn tại.
- Domain hợp lệ.
- Repository accessible.
- Contact route tồn tại.
- Runbook path tồn tại.
- Service name không trùng.
- Lifecycle và criticality là giá trị được hỗ trợ.

## 8. Bước 5 — Tạo application skeleton và health endpoints

Ví dụ dùng Node.js với Express. Phiên bản dependency phải được pin bằng lockfile và chọn theo supported runtime matrix.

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

Các chuỗi approved-version là placeholder. Khi tạo repository thực, thay bằng version đã được platform approve và commit lockfile.

### 8.2. Source server mẫu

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

- Route labels phải có cardinality thấp; không dùng raw URL chứa order ID/customer ID.
- Không log authorization headers, cookies, tokens hoặc payload nhạy cảm.
- Production readiness check phải xác minh dependency quan trọng với timeout giới hạn.
- Liveness chỉ phản ánh process có sống; không dùng dependency outage để liên tục restart mọi pod.
- Tracing có thể được cung cấp bằng OpenTelemetry SDK/auto-instrumentation chuẩn của platform. Bật trace context propagation và verify trace xuất hiện trên backend.
- Tên service phải ổn định giữa catalog, logs, metrics và traces.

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

Các tests import app trực tiếp qua Supertest nên không cần mở port hoặc gọi production endpoint. Giữ server startup trong entry point để test runner không tạo listener ngoài ý muốn.

## 9. Bước 6 — Đóng gói container an toàn

### 9.1. Dockerfile mẫu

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

- Base image nằm trong approved image catalog.
- Image được scan.
- Container chạy non-root.
- Không chứa credentials.
- Dependency lockfile được dùng.
- Image được publish theo immutable digest.
- SBOM/provenance được tạo theo platform policy.
- Runtime filesystem/privileges được giới hạn.

Tag có thể bị thay đổi. Deployment record cần image digest, commit SHA, pipeline run ID và template version.

## 10. Bước 7 — Thiết kế pipeline contract

Pipeline thực hiện cùng chuỗi kiểm tra cho mọi repository được tạo từ golden path.

### 10.1. Pipeline stages

| Stage | Mục tiêu | Output |
| --- | --- | --- |
| Validate | Schema, formatting, metadata | Validation report |
| Lint | Coding conventions | Lint result |
| Test | Unit/contract tests | Test report |
| Security | Dependency, secret, source scan | Findings |
| Build | OCI image | Image |
| Package checks | Image scan, SBOM, provenance | Attestations |
| Publish | Push immutable artifact | Digest |
| Deploy dev | Deploy sandbox | Deployment revision |
| Smoke | Health/readiness/business smoke | Verification report |
| Promote | Approval and progressive rollout | Release record |

### 10.2. Pipeline YAML minh họa

Đây là mô hình stages trung lập để mô tả contract. Map tasks sang CI engine thực tế; pin tool/action versions và dùng protected variables.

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

- Pull request validation không có production secrets.
- Build job chỉ có quyền push vào approved registry khi cần.
- Deployment identity chỉ có quyền trên namespace/environment tương ứng.
- Promotion dùng protected approval.
- Secret scanning và policy failures không được bypass bằng default path.
- Privileged operation có audit record.

### 10.4. Pipeline failure behavior

Pipeline phải:
- Dừng tại required gate bị fail.
- Hiển thị step, error code và remediation.
- Giữ logs/artifacts theo retention policy.
- Không publish artifact nếu security gate fail.
- Không deploy nếu image digest không xác định.
- Không đánh dấu release thành công trước smoke/rollout verification.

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

## 11. Bước 8 — Deployment và runtime guardrails

### 11.1. Kubernetes Deployment mẫu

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

Annotation OpenTelemetry injection chỉ có hiệu lực nếu cluster đã cài và cấu hình OpenTelemetry Operator/instrumentation. Nếu platform dùng agent hoặc SDK khác, thay theo runtime contract.

### 11.2. Guardrails

- Image dùng digest hoặc immutable reference.
- Service account không có quyền thừa.
- Non-root và seccomp.
- Không privilege escalation.
- Drop Linux capabilities không cần thiết.
- Resource requests/limits.
- Startup/liveness/readiness probes phù hợp.
- Secrets lấy từ approved secret manager.
- Network exposure mặc định internal.
- Owner/domain/environment labels bắt buộc.
- Quota và policy được validate trước deploy.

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

Không tạo public LoadBalancer mặc định. External exposure cần ingress/gateway policy, authentication, TLS, rate limits và approval tương ứng.

## 12. Bước 9 — Cấu hình observability

Golden path cung cấp baseline để service mới có telemetry ngay khi deploy.

### 12.1. Ba tín hiệu chính

| Signal | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| Logs | Điều gì đã xảy ra? | Request rejected, dependency error |
| Metrics | Tình trạng thay đổi thế nào? | Request rate, latency, error ratio |
| Traces | Request đi qua component nào? | API → service → database |
| Events | Có thay đổi vận hành nào? | Deployment, scale, policy decision |

### 12.2. Resource attributes

Tối thiểu cần:
- service.name
- service.version
- deployment.environment.name
- service.namespace hoặc domain/team attribute theo convention
- k8s.namespace.name
- k8s.deployment.name
- cloud.region nếu policy cho phép

Dùng stable values. Không dùng user ID, order ID hoặc request ID làm metric label.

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

### 12.3. OpenTelemetry Collector config minh họa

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

Đây là cấu hình minh họa dùng environment expansion của OpenTelemetry Collector. Collector distribution phải chứa exporter tương ứng; cấu hình TLS/authentication và secret injection theo platform security policy. Cấp hai biến môi trường từ secret provider/runtime injection, không commit token hoặc header thật vào YAML.

### 12.4. Metrics baseline

- http_server_requests_total
- http_server_request_duration_seconds
- Process/runtime metrics.
- Request error ratio.
- Dependency request latency/error.
- Readiness state.
- Queue depth nếu service xử lý async.
- Deployment/restart events.

Chọn histogram buckets phù hợp latency objective và tránh labels có cardinality cao.

### 12.5. Dashboard baseline

Một dashboard cho service mới nên có:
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

Alert phải actionable, có severity, owner, runbook và route.

| Alert | Điều kiện minh họa | Action |
| --- | --- | --- |
| High error ratio | 5xx ratio vượt ngưỡng trong cửa sổ liên tục | Kiểm tra release/dependency |
| High latency | p95 vượt service objective | Kiểm tra saturation/dependency |
| Unavailable | Không có ready endpoint | Kiểm tra rollout/probes |
| Restart loop | Restart rate tăng liên tục | Xem logs và resource limits |
| Telemetry missing | Không có samples trong thời gian dự kiến | Kiểm tra instrumentation/exporter |

Ngưỡng thực tế phải theo traffic, SLO và criticality; không dùng ngưỡng ví dụ làm production default.

## 13. Bước 10 — Viết documentation và runbook trong template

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

### 13.2. Documentation phải trả lời

- Ai sở hữu service?
- Service giải quyết vấn đề gì?
- Chạy local thế nào?
- Required environment variables là gì?
- Pipeline stages và gates nào?
- Deploy vào environment nào?
- Dashboard và logs ở đâu?
- Alert route tới ai?
- Rollback thế nào?
- Xóa resource và decommission thế nào?
- Upgrade template ra sao?

### 13.3. Runbook mẫu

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

- README tồn tại.
- Owner/support route hợp lệ.
- Commands khớp runtime.
- Environment variables được mô tả.
- Runbook có safe diagnostics và escalation.
- Links hoạt động.
- Không có secrets hoặc production data.
- Template version/upgrade path hiển thị.

## 14. Bước 11 — Liên kết template, pipeline, docs và observability

Các thành phần cần dùng cùng service identity.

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

Dùng một service ID nhất quán giữa catalog, repository, pipeline, image labels, Kubernetes labels, logs/metrics/traces, dashboard, alerts và runbook. Tránh mỗi subsystem tự đặt tên khác nhau.

### 14.2. Traceability

Từ một production alert, operator cần truy ra:
- Service owner.
- Current deployment.
- Image digest.
- Source commit.
- Pipeline run.
- Template version.
- Recent changes.
- Runbook.
- Support route.

## 15. Bước 12 — Thực hiện lab theo thứ tự

### Task A — Tạo project từ template

1. Mở portal hoặc scaffolder sandbox.
2. Chọn http-service.
3. Nhập orders-api, owner team-commerce, domain commerce.
4. Chọn runtime version được hỗ trợ.
5. Chọn criticality phù hợp môi trường lab.
6. Generate repository.
7. Xác nhận catalog metadata và template version được tạo.
8. Kiểm tra owner/contact references.

**Expected result:** Repository có source, tests, deployment, pipeline, docs và observability directories.

### Task B — Chạy local validation

Trong repository:

~~~bash
npm ci
npm run lint
npm test
npm run build
~~~

Nếu template dùng package manager/runtime khác, dùng commands do generated README công bố.

**Expected result:** Dependency install, lint, tests và syntax/build checks đều pass. Nếu test harness yêu cầu server, chạy test server fixture theo README.

### Task C — Build container

~~~bash
docker build -t orders-api:lab .
docker run --rm -p 8080:8080 -e SERVICE_ENV=development orders-api:lab
~~~

Trong terminal khác:

~~~bash
curl -i http://localhost:8080/healthz
curl -i http://localhost:8080/readyz
curl -i http://localhost:8080/v1/orders
curl -i http://localhost:8080/metrics
~~~

**Expected result:** Health/readiness trả HTTP 200, endpoint mẫu trả JSON và metrics endpoint trả Prometheus exposition format.

### Task D — Push code và chạy pipeline

1. Push branch vào source control.
2. Mở pipeline run được tạo tự động.
3. Kiểm tra validate/catalog stage.
4. Kiểm tra lint và tests.
5. Kiểm tra secret/dependency/source scans.
6. Kiểm tra image build và SBOM/provenance.
7. Xác nhận image digest được publish.
8. Xác nhận pull request không có production deployment permission.

**Expected result:** Pipeline có kết quả từng stage, immutable artifact reference và link tới test/security reports.

### Task E — Deploy vào development

1. Chọn development environment trong deployment workflow.
2. Kiểm tra namespace/quota và policy validation.
3. Deploy image bằng digest.
4. Kiểm tra rollout status.
5. Kiểm tra pod readiness và service endpoints.
6. Chạy smoke test.
7. Ghi deployment revision vào catalog hoặc deployment metadata.

**Expected result:** Workload ready và deployment record trỏ về commit, pipeline run và image digest.

### Task F — Verify observability

1. Tạo một số request tới endpoint orders.
2. Mở logs và tìm service.name=orders-api.
3. Mở metrics và tìm http_server_requests_total.
4. Xác nhận latency histogram có samples.
5. Kiểm tra trace nếu platform instrumentation đã bật.
6. Mở dashboard theo service/environment.
7. Xác nhận alert owner/runbook được gắn.
8. Kiểm tra không có high-cardinality identifiers hoặc secrets trong telemetry.

**Expected result:** Logs, metrics và traces có cùng service identity và environment context.

### Task G — Verify documentation and support

1. Mở service catalog entry.
2. Theo link README/runbook.
3. Xác nhận owner và contact route.
4. Kiểm tra template version và upgrade instructions.
5. Thử tìm troubleshooting cho readiness failure.
6. Kiểm tra decommission instructions.

**Expected result:** Developer có thể tự tìm hướng dẫn và đúng support route mà không cần hỏi người tạo template.

## 16. Bước 13 — Failure injection và troubleshooting

Chỉ inject failure trong local/sandbox. Không tạo lỗi có chủ đích trong production.

### 16.1. Scenario 1 — Thiếu owner metadata

**Thao tác:** Xóa owner khỏi catalog descriptor rồi chạy validation.

**Expected behavior:**
- Catalog validation fail.
- Pipeline chỉ rõ field thiếu.
- Không publish/deploy artifact theo policy.
- Documentation chỉ cách sửa owner reference.

### 16.2. Scenario 2 — Test thất bại

**Thao tác:** Thay expected response của một health contract test.

**Expected behavior:**
- Test stage fail.
- Pipeline dừng trước publish.
- Test report chỉ rõ assertion.
- Không có deployment mới.

### 16.3. Scenario 3 — Image không đạt policy

**Thao tác:** Dùng image test không có approved base/provenance trong sandbox.

**Expected behavior:**
- Image/policy scan báo finding.
- Artifact không được promote.
- Có remediation hoặc exception route được phê duyệt.
- Không bypass gate bằng cách sửa trạng thái pipeline thủ công.

### 16.4. Scenario 4 — Readiness fail

**Thao tác:** Trong local test, thay readiness handler để trả HTTP 503.

**Expected behavior:**
- Workload không được đánh dấu ready.
- Smoke/rollout verification fail.
- Dashboard cho thấy unavailable/readiness signal.
- Runbook chỉ ra kiểm tra logs, deployment và dependencies.

### 16.5. Scenario 5 — Telemetry endpoint sai

**Thao tác:** Đặt OTLP endpoint không reachable trong sandbox.

**Expected behavior:**
- Application không crash chỉ vì telemetry backend unavailable.
- Collector/exporter logs cho thấy delivery failure.
- Telemetry-missing alert được kích hoạt theo policy.
- Developer docs chỉ cách kiểm tra endpoint/network/auth.

### 16.6. Scenario 6 — Contact route stale

**Thao tác:** Dùng contact reference không tồn tại trong catalog test.

**Expected behavior:**
- Metadata validation cảnh báo/fail theo severity.
- Service không được đánh dấu production-ready khi required support route thiếu.
- Owner được chỉ định sửa source of truth.

### 16.7. Troubleshooting matrix

| Symptom | Kiểm tra đầu tiên | Owner thường gặp |
| --- | --- | --- |
| Template generation fail | Input schema, scaffolder logs | Template maintainer |
| Catalog registration fail | Owner/domain/schema | Catalog capability owner |
| Pipeline cannot clone | SCM permission/webhook | Source control integration owner |
| Dependency install fail | Lockfile/registry/network | Application or build platform |
| Image push denied | Registry identity/scope | Registry/integration owner |
| Policy validation fail | Rule ID, metadata, image provenance | Policy/platform owner |
| Pod ImagePullBackOff | Image digest/registry access | Runtime/infrastructure |
| Pod CrashLoopBackOff | Container logs/config/probes | Application owner |
| No metrics | Scrape target/endpoint/labels | Observability owner |
| No traces | SDK/collector endpoint/propagation | Application/observability owner |
| Alert not routed | Service owner/contact/on-call metadata | Service owner/support platform |

## 17. Bước 14 — Đánh giá developer experience và golden path quality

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

Đánh giá riêng từng service:
- Logs structured and searchable.
- Metrics available.
- Traces propagated.
- Dashboard linked.
- Alerts actionable.
- SLO defined.
- Owner and runbook attached.

Không dùng một điểm tổng để che giấu việc thiếu critical alert hoặc owner. Hiển thị từng capability và severity.

### 17.4. Baseline và target

Đo trước khi rollout golden path, sau đó đặt target theo hiện trạng. Acceptance cho lab:
- Generated repository passes required checks.
- First development deployment không cần manual infrastructure ticket.
- Health/readiness và metrics có sẵn.
- Catalog có owner và support route.
- Runbook có troubleshooting và cleanup.
- Pipeline artifact traceable tới commit, image digest và deployment.

Đây là mục tiêu lab, không phải benchmark của toàn tổ chức.

## 18. Bước 15 — Versioning và maintenance

Golden path là sản phẩm được duy trì, không phải repository mẫu tạo xong rồi bỏ.

### 18.1. Version các thành phần

- Template version.
- Pipeline contract version.
- Runtime/base image version.
- Deployment module version.
- Observability package/version.
- Policy bundle version.
- Documentation version.

### 18.2. Upgrade strategy

- Ghi template version vào generated repository.
- Có release notes và migration guide.
- Phân biệt generated files và consumer-owned files.
- Hỗ trợ update có kiểm soát.
- Test upgrade trên representative sample services.
- Canary template release với pilot consumers.
- Có deprecation window.
- Theo dõi adoption và failed upgrades.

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

Thu feedback từ template generation errors, pipeline stage failures, support tickets, developer interviews, search/no-result queries, observability gaps, incident actions và upgrade adoption. Mỗi thay đổi cần owner, rationale, compatibility impact và release note.

## 19. Cleanup và decommission lab resources

Trước khi cleanup:
- Xác định namespace/repository/image chỉ phục vụ lab.
- Kiểm tra không có workload hoặc data cần giữ.
- Không xóa shared resources.
- Dùng owner/environment tags để xác nhận phạm vi.
- Ghi lại evidence cần cho bài thực hành.

Cleanup theo thứ tự:
1. Scale down/delete lab deployment.
2. Delete lab service/ingress nếu được tạo.
3. Delete namespace nếu namespace chỉ dành riêng cho lab và được phép.
4. Xóa test registry tag/image theo retention policy.
5. Xóa temporary secrets/identities được cấp cho lab.
6. Xóa sandbox resources tạo qua provisioning workflow.
7. Giữ source repository nếu cần làm portfolio; nếu xóa, tuân theo repository retention.
8. Xác nhận không còn billable resources.
9. Xác nhận catalog lifecycle chuyển về archived/retired nếu service record được tạo thật.

Không xóa database, namespace, identity hoặc registry dùng chung chỉ dựa vào tên gần giống. Nếu không có quyền cleanup, giao cho resource owner qua quy trình chuẩn.

## 20. Acceptance checklist

| Hạng mục | Tiêu chí đạt | Evidence |
| --- | --- | --- |
| Template | Input validation và defaults hoạt động | Generated repository |
| Catalog | Owner/domain/lifecycle/support metadata hợp lệ | Catalog validation |
| Application | Health/readiness/business endpoint hoạt động | HTTP responses |
| Tests | Lint/unit/contract tests pass | Test report |
| Container | Non-root, scan pass, digest immutable | Image scan/metadata |
| Pipeline | Required stages và gates hoạt động | Pipeline run |
| Deployment | Sandbox rollout thành công | Deployment revision |
| Policy | Resource/security defaults được enforce | Policy report |
| Documentation | README/runbook/troubleshooting đầy đủ | Docs review |
| Logs | Structured logs có service identity | Log query |
| Metrics | Request/error/latency metrics có samples | Metrics query |
| Traces | Trace context tới backend nếu instrumentation bật | Trace view |
| Dashboard | Service/environment filter hoạt động | Dashboard link |
| Alerts | Owner, severity, runbook và route được gắn | Alert config |
| Traceability | Commit → pipeline → image digest → deployment | Release record |
| Cleanup | Lab resources được dọn đúng scope | Resource inventory |

## 21. Rubric đánh giá lab

| Mức | Mô tả |
| --- | --- |
| Cơ bản | Template tạo repository; application chạy; pipeline lint/test/build; README có hướng dẫn |
| Đạt yêu cầu | Có catalog metadata, policy gates, image digest, deployment sandbox, health/readiness, metrics và runbook |
| Tốt | Có logs/traces, dashboards/alerts, failure injection, traceability, support route và cleanup evidence |
| Xuất sắc | Có template versioning/upgrade, policy simulation, SLO, developer journey metrics, rollback và consumer feedback loop |

Một lab đạt không chỉ vì service chạy được. Golden path phải giúp developer lặp lại cách tạo, kiểm tra, deploy và vận hành service một cách có thể dự đoán.

## 22. Bài mở rộng

1. Thêm template option cho worker/event consumer.
2. Thêm async job và queue dependency với ownership metadata.
3. Tạo OpenAPI contract và contract tests.
4. Tích hợp workload identity và secret reference.
5. Thêm policy-as-code cho public exposure.
6. Thêm canary rollout và automated rollback.
7. Tạo SLO dashboard với availability/latency objectives.
8. Tạo scheduled job kiểm tra template drift.
9. Xây automated template upgrade PR.
10. Tích hợp software catalog dependency graph.
11. Thêm SBOM/provenance verification trước promotion.
12. Tạo self-service decommission workflow.
13. Đo onboarding funnel và time-to-first-value.
14. So sánh golden path với service tạo thủ công bằng cùng acceptance criteria.

## 23. Case study: golden path cho 20 application teams

**Bối cảnh giả định:** Một tổ chức có 20 application teams và ba runtime chính. Trước golden path:
- Mỗi team tự viết pipeline.
- Chỉ một phần service có owner metadata.
- Health endpoints không thống nhất.
- Metrics labels khác nhau.
- Security scan được chạy thủ công.
- Onboarding service mới mất nhiều ngày vì cần nhiều ticket.

Platform team đề xuất golden path cho HTTP service, sau đó mở rộng cho worker và event consumer.

### 23.1. Thiết kế

- Template sinh repository, catalog metadata, tests, Dockerfile, deployment manifests và docs.
- Pipeline chuẩn hóa validate, test, scan, build, publish, deploy và smoke.
- Guardrails enforce non-root, resource limits, probes, image digest và least privilege.
- Observability baseline cung cấp logs, metrics, traces và dashboard.
- Support profile liên kết owner, contact và runbook.

### 23.2. Pilot

Chọn ba teams:
- Một team dùng runtime phổ biến.
- Một team có dependency integration.
- Một team mới onboard.

Thu thập time-to-first-deploy, template generation failures, pipeline failure reasons, manual handoffs, docs helpfulness và observability coverage.

### 23.3. Rollout

- Sửa friction từ pilot.
- Publish template version 1.0.
- Công bố support scope và upgrade policy.
- Mở onboarding cohort theo domain.
- Theo dõi adoption và exceptions.
- Deprecate starter repositories cũ theo migration window.

### 23.4. Thành công được đo bằng gì?

- Developer tự tạo và deploy service nhanh hơn.
- Service mới có owner/catalog metadata.
- Required pipeline gates chạy nhất quán.
- Health/readiness và telemetry có sẵn.
- Support tickets về setup giảm.
- Platform team nâng cấp template có kiểm soát.
- Consumer teams hiểu cách override và khi nào cần exception.

Không kết luận thành công chỉ dựa trên số repository được tạo. Cần xác minh service thực sự deployed, observable và được owner vận hành.

## 24. Checklist trước khi công bố golden path

| Câu hỏi | Bằng chứng |
| --- | --- |
| Consumer/use case được xác định? | User journey and contract |
| Inputs/outputs có schema? | Template schema |
| Owner/domain/lifecycle validation có? | Catalog checks |
| Generated project build/test được? | CI result |
| Template version được ghi? | Generated metadata |
| Pipeline stages/gates rõ? | Pipeline contract |
| Secrets không xuất hiện trong logs/artifacts? | Secret scan |
| Image digest/provenance được lưu? | Artifact metadata |
| Deployment defaults an toàn? | Manifest/policy checks |
| Resource requests/limits phù hợp? | Runtime review |
| Health/readiness semantics đúng? | Smoke/rollout tests |
| Logs/metrics/traces có service identity? | Telemetry evidence |
| Dashboard và alerts có owner? | Observability config |
| README/troubleshooting/runbook có? | Docs review |
| Support route được xác minh? | Contact check |
| SLO/support tier phù hợp? | Service profile |
| Failure scenarios đã test? | Lab evidence |
| Rollback/cleanup có hướng dẫn? | Runbook |
| Upgrade/deprecation policy rõ? | Lifecycle docs |
| Consumer pilot feedback đã xử lý? | Pilot report |
| Adoption metrics có baseline? | DX dashboard |
| Maintainers và capacity đã nhận? | Ownership record |

## 25. Ghi nhớ

- Golden path là sản phẩm end-to-end kết nối template, catalog, pipeline, guardrails, documentation, observability và support.
- Bắt đầu từ developer journey và contract; định nghĩa inputs, outputs, defaults, supported scope và acceptance criteria trước khi scaffold.
- Template sinh service metadata, tests, deployment config, docs và observability baseline; generated code phải có version và upgrade path.
- Pipeline kiểm tra metadata, lint, tests, security, image, provenance, deploy và smoke; không promote artifact khi required gate fail.
- Guardrails cần least privilege, non-root, resource limits, probes, immutable image, secret references và internal exposure mặc định.
- Logs, metrics và traces dùng stable service identity; tránh high-cardinality labels và sensitive data.
- Dashboard/alerts phải actionable, có owner, severity, runbook và escalation route.
- Documentation và examples là một phần deliverable; README, troubleshooting, operations và decommission có ngay từ template.
- Traceability nối commit, pipeline run, image digest, deployment revision và catalog entity.
- Failure injection trong sandbox chứng minh gates và runbooks hoạt động, không chỉ happy path.
- Cleanup, versioning, maintenance và feedback là một phần lifecycle của golden path.
- Đo time-to-first-deploy, first-run success, support handoffs, telemetry coverage và consumer outcomes; không dùng số repository tạo ra làm thước đo duy nhất.

**Câu hỏi tự kiểm tra:** Một team tạo service từ template và pipeline báo deploy thành công, nhưng catalog thiếu owner, readiness chưa đạt, dashboard không có metrics và runbook không có support route. Bạn sẽ sửa golden path contract, template, pipeline gates, observability và acceptance criteria như thế nào để tình huống này không lặp lại?
