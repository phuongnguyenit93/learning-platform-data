# Deploying the Agent and APM for Kubernetes Workloads

An application Pod in `Running` state does not prove telemetry is reaching Datadog. A healthy Agent does not prove applications are instrumented either. This hands-on lab deploys two sample services, connects tracers to the node-local Agent, and traces a request path across both services.

You will use Helm to install the Agent, a Unix Domain Socket (UDS) to send traces from applications, and the `dd-trace` library for a CommonJS Node.js app. The expected outcome is workload metrics alongside a distributed trace containing spans from `checkout-api` and `inventory-api`, plus the ability to distinguish deployment errors, tracer connection errors, and intake errors.

All namespace names, service names, and responses are strictly for the lab. The files described are lab artifacts for learners to create in a dedicated working directory. No real API keys appear in manifests or sample code.

## 1. Architecture and lab scope

```mermaid
flowchart LR
    C[curl from workstation] --> F[kubectl port-forward]
    F --> A[Pod checkout-api]
    A -->|Internal HTTP, propagating trace context| B[Service and Pod inventory-api]
    A -->|UDS on A's node| N1[Node Agent / Trace Agent]
    B -->|UDS on B's node| N2[Node Agent / Trace Agent]
    N1 -->|Outbound connection| D[Datadog intake for chosen site]
    N2 -->|Outbound connection| D
    CA[Cluster Agent] -->|Metadata and cluster-level features| N1
    CA --> N2
```

The two workloads may land on the same node or different nodes. Each app uses the Agent socket on the node where it runs; never share a socket file across nodes via Service DNS.

| Component | Role in this lab |
| --- | --- |
| Node Agent | Collects node/container telemetry per deployment config |
| Trace Agent | Receives traces from tracers and forwards to backend |
| Cluster Agent | Provides cluster-wide metadata and features |
| Application tracer | Creates spans and propagates context across instrumented calls |
| Kubernetes Service | Routes business requests between the two workloads |
| Datadog UI | Inspects workloads, services, and traces in the right site/scope |

Business traces in this lab do not traverse the Kubernetes API server to reach the Cluster Agent. Keep metadata paths distinct from the `tracer → Trace Agent → intake` path when troubleshooting.

### 1.1. Why Helm and image-embedded instrumentation

This lab uses one explicit path so every configuration is visible: Helm manages the Agent, the app image bundles the tracer, and startup preloads the tracer. Single Step Instrumentation (SSI) and Admission Controller are alternative options that must be managed as their own deployment method.

Do not simultaneously enable multiple library injection methods on the same workload without understanding how they interact. In the sample configuration, injection is disabled so Pods use the exact tracer packaged inside the image.

Datadog supports UDS, TCP, and Kubernetes Service transport for APM, with UDS recommended in Kubernetes APM documentation. [Kubernetes APM Trace Collection](https://docs.datadoghq.com/containers/kubernetes/apm/).

### 1.2. Environment prerequisites

You need a lab cluster with Linux nodes, permissions to install the Agent via Helm, and permissions to create workloads in a dedicated namespace. Nodes need sufficient resources, image-pull access, and outbound connectivity to the required Datadog endpoints for your site.

The manual UDS flow uses `hostPath` to mount the socket directory. If your environment disallows `hostPath`, select a supported mechanism for your distribution before deploying; never weaken cluster policies just to copy a lab example verbatim. Kubernetes notes that `hostPath` exposes the node's filesystem and must be managed carefully. [Kubernetes hostPath Volumes](https://kubernetes.io/docs/concepts/storage/volumes/#hostpath).

You need `kubectl`, Helm, Docker (or an equivalent image builder), `npm`, and a compatible Node.js runtime to prepare the app. Shell commands below use Bash syntax; in PowerShell, adjust line continuations and variable assignments accordingly.

### 1.3. Recording versions before starting

Never record `"latest"` in a deployment inventory. Choose and record:

```text
Kubernetes version and distribution:
Helm chart version:
Rendered Node Agent / Cluster Agent image versions:
Node.js base image tag/digest and architecture:
dd-trace version pinned in package-lock.json:
Application image digest:
Datadog site, cluster name, and environment:
```

Check Kubernetes/Agent versions against compatibility matrices and distribution-specific guides. Datadog specifies minimum Agent/Cluster Agent versions for certain Kubernetes versions. [Installing the Datadog Agent on Kubernetes](https://docs.datadoghq.com/containers/kubernetes/installation/).

For the sample app, choose Node.js and `dd-trace` versions supported together for your OS/architecture; do not infer compatibility simply because `npm install` succeeds. [Node.js Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/nodejs/).

## 2. Preparing context, namespaces, and credentials

### 2.1. Verifying the target cluster

```shell
kubectl config current-context
kubectl get nodes -o wide
helm version
```

Confirm the context points to your chosen lab cluster. All subsequent `kubectl` and `helm` commands operate on the active context; namespaces do not protect against targeting the wrong cluster.

This lab uses `datadog-lab` for the Agent and `apm-lab` for the applications. Create them only if they do not already exist and belong to no other system:

```shell
kubectl create namespace datadog-lab
kubectl create namespace apm-lab
```

If the cluster already runs Datadog via another release or Operator, do not install a second Agent set on the same nodes. Align with the cluster administrator to map onto the existing setup, or use an isolated lab cluster.

### 2.2. Providing the API key via a Secret

Provision a valid API key for the right organization/site using your team's secrets workflow. In a lab, one way to create a Secret from a separate credential file is:

```shell
kubectl create secret generic datadog-api-key \
  --namespace datadog-lab \
  --from-file=api-key=<API_KEY_FILE>
```

Replace `<API_KEY_FILE>` with a prepared file holding only the key value without BOM or trailing newlines. Keep that file out of repositories and shared folders. Never run `kubectl get secret -o yaml` and paste the output into lab records.

The Secret must reside in the same namespace as the Agent release and contain the `api-key` key. Applications do not need an API key to send traces to the Agent socket in this setup. Do not copy the Secret into the application namespace just because APM shows no data.

### 2.3. Setting site explicitly

`site` is your organization's Datadog intake destination, not the cluster name. In the values below, replace `<DATADOG_SITE>` with your real site per Datadog documentation. Do not leave an example site when your API key belongs to an organization on another site.

Keep API keys out of values files and CLI arguments where they appear in process listings. Rendered manifests and diffs should also be treated as internal configuration artifacts when sharing outputs.

## 3. Installing the Agent and enabling the APM UDS receiver

### 3.1. Fetching the chart and selecting a version

```shell
helm repo add datadog https://helm.datadoghq.com
helm repo update
helm search repo datadog/datadog --versions
```

Pick `<CHART_VERSION>` after checking your environment. Inspect the values schema for that exact version:

```shell
helm show values datadog/datadog --version <CHART_VERSION>
```

Put only required overrides into `agent-values.yaml`; do not copy all defaults and treat them as fixed across chart versions.

### 3.2. Values for this lab

```yaml
targetSystem: linux

datadog:
  apiKeyExistingSecret: datadog-api-key
  site: <DATADOG_SITE>
  clusterName: apm-k8s-lab
  tags:
    - env:lab
    - team:learning-platform
  apm:
    socketEnabled: true
    socketPath: /var/run/datadog/apm.socket
    hostSocketPath: /var/run/datadog
    portEnabled: false
    instrumentation:
      enabled: false
  logs:
    enabled: false

clusterAgent:
  enabled: true
  admissionController:
    enabled: false
```

These keys belong to the Datadog Helm chart; verify them against your pinned version. The chart uses `apiKeyExistingSecret` to reference a Secret with key `api-key`; socket/port flags and instrumentation flags control distinct settings. [Datadog Helm Chart Reference](https://github.com/DataDog/helm-charts/blob/main/charts/datadog/README.md).

This lab does not enable container log collection or profiling. `kubectl logs` still works to inspect Pod stdout/stderr, but that does not mean logs are stored in Datadog.

`portEnabled: false` is an intentional receiver choice for UDS. Do not flip it to `true` just to bypass a socket permission error without confirming which transport applications should use.

### 3.3. Rendering and installing

```shell
helm template dd-lab datadog/datadog \
  --namespace datadog-lab \
  --version <CHART_VERSION> \
  --values agent-values.yaml
```

Review the rendered workloads, service accounts/RBAC, volumes, images, and receivers. If using Helm dry-run/diff, verify your Helm/plugin version behavior; do not assume dry-run guarantees admission or runtime permissions will succeed.

Once the configuration fits the lab cluster:

```shell
helm upgrade --install dd-lab datadog/datadog \
  --namespace datadog-lab \
  --version <CHART_VERSION> \
  --values agent-values.yaml \
  --wait --timeout 5m
```

Avoid adding `--reuse-values` out of habit if you do not know prior settings; old overrides can make live state diverge from the file you just reviewed.

### 3.4. Verifying the Agent before deploying applications

```shell
helm status dd-lab --namespace datadog-lab
kubectl get daemonset,deployment,pods -n datadog-lab -o wide
```

Read actual DaemonSet and Deployment names from output, then verify rollouts:

```shell
kubectl rollout status daemonset/<AGENT_DAEMONSET> -n datadog-lab --timeout=180s
kubectl rollout status deployment/<CLUSTER_AGENT_DEPLOYMENT> -n datadog-lab --timeout=180s
```

Confirm ready Agent Pods cover all nodes expected to run workloads. Nodes with taints, node selectors, or tight resources may lack an Agent Pod even while existing Pods look healthy.

Select an actual Agent Pod and the exact container name:

```shell
kubectl exec -n datadog-lab <AGENT_POD> -c agent -- agent status
kubectl logs -n datadog-lab <AGENT_POD> -c trace-agent --since=10m
```

Container names must match the rendered chart. Record the APM receiver status, any collection/connection errors, and the check timestamp; do not dump unreviewed full output into shared locations.

If the Agent isn't ready, fix deployment first. Seeing zero request spans at this stage before deploying tracers is expected.

## 4. Preparing the instrumented application image

The demo app uses one image for both service names. It exposes a few static routes with no real payment or customer data. The goal is one inbound HTTP span, one outbound call, and one inbound span on the target service.

### 4.1. Creating package and pinning tracer version

In the lab app directory, run:

```shell
npm init -y
npm install --save-exact dd-trace@<TRACER_VERSION>
```

Replace `<TRACER_VERSION>` with the version chosen from the compatibility matrix. Keep `package.json` and `package-lock.json` with source so future builds share the same dependency graph. Never install the tracer via a container startup command on every Pod boot.

The Node.js tracer must initialize before modules it instruments. CommonJS preloading via `node --require dd-trace/init ...` is documented in Datadog's Node.js guide. ESM and bundled apps have different requirements; do not apply the CommonJS flag blindly to every app. [Tracing Node.js Applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/nodejs/).

### 4.2. Source `app.cjs`

```javascript
'use strict';

const http = require('node:http');
const { URL } = require('node:url');

const serviceName = process.env.DD_SERVICE || 'apm-demo';
const downstreamBase = process.env.DOWNSTREAM_URL || 'http://inventory-api:3000';
const routes = {
  '/checkout': '/inventory',
  '/checkout-slow': '/inventory-slow',
  '/checkout-error': '/inventory-error'
};

const server = http.createServer((req, res) => {
  const path = new URL(req.url, 'http://local.invalid').pathname;
  const started = Date.now();

  function reply(status, details) {
    if (res.writableEnded) return;
    res.writeHead(status, { 'content-type': 'application/json' });
    res.end(JSON.stringify({ service: serviceName, ...details }));
    if (path !== '/healthz') {
      console.log(JSON.stringify({
        event: 'request_completed',
        service: serviceName,
        path,
        status,
        duration_ms: Date.now() - started
      }));
    }
  }

  if (path === '/healthz') return reply(200, { ready: true });
  if (req.method !== 'GET') return reply(405, { error: 'method_not_allowed' });

  if (path === '/inventory') return reply(200, { available: true });
  if (path === '/inventory-error') return reply(500, { error: 'demo_inventory_error' });
  if (path === '/inventory-slow') {
    setTimeout(() => reply(200, { available: true, demo_delay_ms: 400 }), 400);
    return;
  }

  const downstreamPath = routes[path];
  if (!downstreamPath) return reply(404, { error: 'route_not_found' });

  const target = new URL(downstreamPath, downstreamBase);
  const call = http.get(target, (upstream) => {
    upstream.resume();
    upstream.on('end', () => {
      const status = upstream.statusCode || 502;
      reply(status, { downstream_status: status });
    });
    upstream.on('error', () => reply(502, { error: 'upstream_response_error' }));
  });
  call.setTimeout(2000, () => call.destroy(new Error('demo_upstream_timeout')));
  call.on('error', () => reply(502, { error: 'upstream_unreachable' }));
});

server.listen(3000, '0.0.0.0', () => {
  console.log(JSON.stringify({ event: 'listening', service: serviceName, port: 3000 }));
});

process.on('SIGTERM', () => server.close());
```

`/checkout-slow` calls `/inventory-slow`; a fixed 400 ms delay on the target service makes an easily observable difference. `/checkout-error` receives HTTP 500 from inventory and returns the same status to the caller. Downstream connection failures return 502, distinguishing them from the demo 500 error.

The code includes minimal stdout logging for request reconciliation. It does not configure Datadog log collection or demonstrate trace ID log correlation. Do not add user payloads or identifiers to span tags in this lab.

### 4.3. Dockerfile and image

```dockerfile
ARG NODE_IMAGE
FROM ${NODE_IMAGE}

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY app.cjs ./

USER node
EXPOSE 3000
CMD ["node", "--require", "dd-trace/init", "app.cjs"]
```

`NODE_IMAGE` must be a chosen compatible Node.js image containing the `node` user and `npm` as expected by the Dockerfile. Choose a Linux image matching node architectures; record an explicit tag/digest in your build log. If another base image lacks user `node`, adapt the Dockerfile and security context to your image rather than running as root for convenience.

Build and push to your lab registry:

```shell
docker build \
  --build-arg NODE_IMAGE=<NODE_IMAGE_TAG_OR_DIGEST> \
  --tag <REGISTRY>/apm-k8s-lab:v1 .
docker push <REGISTRY>/apm-k8s-lab:v1
```

Replace placeholders before running. Nodes must be able to pull the image; configure image pull secrets if required by your registry. Record the pushed digest and use it instead of a mutable tag when you want an immutable artifact reference.

Never embed Datadog API keys into Dockerfiles, build args, or images. The application tracer only needs the receiver endpoint and the tags configured next.

## 5. Deploying both workloads and mounting the socket

### 5.1. Consistent tags across workload, Pod, and tracer

Place `tags.datadoghq.com/env`, `service`, and `version` labels on both the Deployment and Pod template. For the tracer, inject `DD_ENV`, `DD_SERVICE`, and `DD_VERSION` from Pod labels via the Downward API.

Datadog uses these three tags for Unified Service Tagging and recommends setting them on workloads/Pods as well as tracer environment variables. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

The Downward API exposes Pod metadata as environment variables, avoiding duplicate values across multiple places. [Kubernetes Pod Environment Variables](https://kubernetes.io/docs/tasks/inject-data-application/environment-variable-expose-pod-information/).

Never set `service` to the Pod name. Pod names change across rollouts and replicas; `service` must remain stable for version comparisons and dependency mapping.

### 5.2. Manifest `workload.yaml`

Replace `<APP_IMAGE>` in both Deployments with the built image, preferably by digest. All resources below will be applied to namespace `apm-lab` in the next step.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  labels:
    app: checkout-api
    tags.datadoghq.com/env: lab
    tags.datadoghq.com/service: checkout-api
    tags.datadoghq.com/version: v1
spec:
  replicas: 1
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
        tags.datadoghq.com/env: lab
        tags.datadoghq.com/service: checkout-api
        tags.datadoghq.com/version: v1
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        kubernetes.io/os: linux
      containers:
        - name: app
          image: <APP_IMAGE>
          ports:
            - name: http
              containerPort: 3000
          env:
            - name: DD_ENV
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/env']
            - name: DD_SERVICE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/service']
            - name: DD_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/version']
            - name: DD_TRACE_AGENT_URL
              value: unix:///var/run/datadog/apm.socket
            - name: DOWNSTREAM_URL
              value: http://inventory-api:3000
          volumeMounts:
            - name: apm-socket-dir
              mountPath: /var/run/datadog
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            initialDelaySeconds: 3
            periodSeconds: 5
          securityContext:
            runAsNonRoot: true
            runAsUser: 1000
            allowPrivilegeEscalation: false
            capabilities:
              drop: [ALL]
      volumes:
        - name: apm-socket-dir
          hostPath:
            path: /var/run/datadog
            type: Directory
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
spec:
  selector:
    app: checkout-api
  ports:
    - name: http
      port: 3000
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
  labels:
    app: inventory-api
    tags.datadoghq.com/env: lab
    tags.datadoghq.com/service: inventory-api
    tags.datadoghq.com/version: v1
spec:
  replicas: 1
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
        tags.datadoghq.com/env: lab
        tags.datadoghq.com/service: inventory-api
        tags.datadoghq.com/version: v1
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        kubernetes.io/os: linux
      containers:
        - name: app
          image: <APP_IMAGE>
          ports:
            - name: http
              containerPort: 3000
          env:
            - name: DD_ENV
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/env']
            - name: DD_SERVICE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/service']
            - name: DD_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/version']
            - name: DD_TRACE_AGENT_URL
              value: unix:///var/run/datadog/apm.socket
          volumeMounts:
            - name: apm-socket-dir
              mountPath: /var/run/datadog
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            initialDelaySeconds: 3
            periodSeconds: 5
          securityContext:
            runAsNonRoot: true
            runAsUser: 1000
            allowPrivilegeEscalation: false
            capabilities:
              drop: [ALL]
      volumes:
        - name: apm-socket-dir
          hostPath:
            path: /var/run/datadog
            type: Directory
---
apiVersion: v1
kind: Service
metadata:
  name: inventory-api
spec:
  selector:
    app: inventory-api
  ports:
    - name: http
      port: 3000
      targetPort: http
```

These resource settings are a baseline for the demo app and should be observed in your lab. They do not represent Agent or production workload sizing.

### 5.3. Relationship between hostPath and socket URL

Three places must align:

| Location | Value in this lab |
| --- | --- |
| Agent host socket directory | `/var/run/datadog` |
| Mount inside application container | `/var/run/datadog` |
| Tracer connection URL | `unix:///var/run/datadog/apm.socket` |

With Helm, the Agent creates the socket inside the configured host directory; the app mounts that directory and uses `DD_TRACE_AGENT_URL` to point to the socket. [Configure Application Pods via UDS](https://docs.datadoghq.com/containers/kubernetes/apm/#configure-your-application-pods-to-submit-traces-to-datadog-agent).

`type: Directory` requires the host directory to exist already, catching unready nodes. Even an empty directory created manually does not prove the Agent socket is listening. Inspect the actual file and process if errors occur.

Do not use `localhost:8126` as the Node Agent address inside this application Pod: `localhost` refers to the app Pod's network namespace, whereas this lab does not deploy a Trace Agent sidecar inside the Pod.

### 5.4. Applying and verifying both rollouts

```shell
kubectl apply --dry-run=server -n apm-lab -f workload.yaml
kubectl apply -n apm-lab -f workload.yaml
kubectl rollout status deployment/checkout-api -n apm-lab --timeout=180s
kubectl rollout status deployment/inventory-api -n apm-lab --timeout=180s
kubectl get pods,services -n apm-lab -o wide
```

If dry-run is rejected by policy, inspect the exact resource and reason. If rollout times out, inspect events and container states instead of blindly re-running `apply`.

After rollout, record which node each app Pod runs on. Check the Agent Pod on each of those nodes; an Agent running on another node does not provide a socket to a Pod on a node without an Agent.

Readiness `/healthz` only reports that the app process answers that route. It does not check whether the tracer can send or whether intake received traces; the APM checks below are still required.

## 6. Generating bounded traffic and knowing expected outcomes

### 6.1. Opening port-forward to checkout

In a separate terminal:

```shell
kubectl port-forward -n apm-lab service/checkout-api 8080:3000
```

Keep this terminal running during testing. `port-forward` only routes requests from your machine to the app Service; it does not carry traces instead of the configured socket/Agent path.

In another terminal, call each route once:

```shell
curl --silent --show-error --max-time 5 \
  --write-out '\nHTTP %{http_code} time=%{time_total}s\n' \
  http://127.0.0.1:8080/checkout

curl --silent --show-error --max-time 5 \
  --write-out '\nHTTP %{http_code} time=%{time_total}s\n' \
  http://127.0.0.1:8080/checkout-slow

curl --silent --show-error --max-time 5 \
  --write-out '\nHTTP %{http_code} time=%{time_total}s\n' \
  http://127.0.0.1:8080/checkout-error
```

Expected results from the sample code:

| Route called from workstation | Inventory route | Expected HTTP | What to check |
| --- | --- | --- | --- |
| `/checkout` | `/inventory` | 200 | Normal call chain |
| `/checkout-slow` | `/inventory-slow` | 200 | Simulated ~400 ms delay at inventory |
| `/checkout-error` | `/inventory-error` | 500 | Demo error response at both downstream and upstream |

End-to-end timing also includes network, CPU scheduling, and port-forward overhead; it will not equal exactly 400 ms. HTTP 502 indicates the upstream call did not complete normally—check connectivity/responses before interpreting 502 as the demo 500 error.

### 6.2. Sending a short batch of requests

Once the three single calls work, generate a bounded repeated batch in Bash:

```shell
for i in $(seq 1 10); do
  for route in checkout checkout-slow checkout-error; do
    curl --silent --show-error --max-time 5 \
      --output /dev/null \
      --write-out "${route} HTTP=%{http_code} seconds=%{time_total}\n" \
      "http://127.0.0.1:8080/${route}"
  done
  sleep 1
done
```

This is a small 30-request batch for observation, not a benchmark or stress test. Record the absolute timestamps and timezone of the run. HTTP 500 on the error route is expected; `curl` output lets you verify responses without printing payloads.

Readiness probes or other test calls can produce additional spans. Do not compare total UI spans against 30 requests and conclude double-collection. A single cross-service request also creates multiple spans, and sampling/retention affect which detailed traces remain searchable.

### 6.3. Inspecting stdout over the matching window

```shell
kubectl logs -n apm-lab deployment/checkout-api -c app --since=10m
kubectl logs -n apm-lab deployment/inventory-api -c app --since=10m
```

Use logs to reconcile demo routes/statuses and spot tracer errors if any appear. With multiple replicas, inspect specific Pods instead of assuming a Deployment-level `logs` command retrieves output from every instance.

Do not flip both the Agent and tracer to cluster-wide debug mode the moment a trace is missing. First confirm the request ran, which instance handled it, and which hop lacks evidence.

## 7. Verifying from Kubernetes to Datadog

### 7.1. Deployment-layer evidence

Check three distinct areas:

| Area | Evidence needed |
| --- | --- |
| Agent | Pods and containers ready on all nodes running the applications |
| Applications | Both rollouts complete, Services have endpoints, requests return expected outcomes |
| Instrumentation | Image contains tracer, actual command preloads it, env/socket URL match |

Inspect workloads and events:

```shell
kubectl get pods -n apm-lab -o wide
kubectl describe pod -n apm-lab <APPLICATION_POD>
kubectl get events -n apm-lab --sort-by=.metadata.creationTimestamp
```

`describe` may show environment configuration; review output before sharing. Never dump all environment variables or Secrets just to debug a connection error.

### 7.2. Checking tracer settings received by the container

Select a specific Pod if multiple replicas exist. Example Node one-liner printing only known lab fields:

```shell
kubectl exec -n apm-lab <APPLICATION_POD> -c app -- node -e \
  'console.log({env:process.env.DD_ENV,service:process.env.DD_SERVICE,version:process.env.DD_VERSION,agentUrl:process.env.DD_TRACE_AGENT_URL})'
```

Expect `lab`, the Pod's service name, version `v1`, and the configured UDS URL. Matching env vars do not prove the tracer loaded: verify the container command and startup/connection logs.

Check the socket file type using the runtime inside the image:

```shell
kubectl exec -n apm-lab <APPLICATION_POD> -c app -- node -e \
  'const fs=require("node:fs");const s=fs.statSync("/var/run/datadog/apm.socket");console.log({isSocket:s.isSocket(),mode:(s.mode&0o777).toString(8),uid:s.uid,gid:s.gid})'
```

`isSocket: true` confirms the file type visible from the container at that moment. It does not prove the receiver process is reading traces or that the app UID has permission to connect. Tracer errors and Trace Agent status still need to be checked together.

If the file does not exist, check the app's node, Agent on that node, hostPath/mount path, and socket path. If permission is denied, check UID/GID/mode and your security policies; never loosen permissions broadly across all of `/var/run`.

### 7.3. Checking whether the Agent receives and forwards

Inspect `agent status` and `trace-agent` logs on the exact node that handled the workload. Distinguish:

1. Receiver is not running or receives nothing from the app.
2. Receiver receives traces but encounters processing or limit errors.
3. Agent has data to send but hits outbound, authentication, or site errors.

Exact messages and counters can change across Agent versions. Record actual metric names, values, and timestamps in your notes instead of copying a status line from another environment.

Datadog documents checking SDK–Agent errors in the application's tracer startup/debug logs. [APM Connection Errors](https://docs.datadoghq.com/tracing/troubleshooting/connection_errors/).

A passing health endpoint or successful socket `stat` does not replace observing traces from real requests reaching their destination.

### 7.4. Inspecting workloads and services in Datadog

Open your organization's exact site. Filter to the test batch window, `env:lab`, cluster `apm-k8s-lab`, and namespace `apm-lab` on pages supporting those filters.

In Containers/Kubernetes views, find the workloads and their nodes. Verify labels/tags, container status, and available resource metrics. Presence of metrics proves the metrics pipeline works—not APM.

In APM, find `checkout-api` and `inventory-api`, checking `env` and `version`. If a service was named after an image or default fallback, inspect actual tags/env before building dashboards around the wrong name.

### 7.5. Opening a representative distributed trace

Start from the service and test window, then open an appropriate trace. Expect the call structure:

```text
checkout-api inbound request
  └─ checkout-api HTTP client call
       └─ inventory-api inbound request
```

Exact operation and resource names depend on the tracer, plugin, and version. The goal is one trace containing spans for both services, a sensible parent/child relationship, and matching HTTP statuses—not forcing the UI to match a screenshot word-for-word.

For the slow route, check the wait sitting on the inventory call and inventory server span. For the error route, check HTTP 500 and how spans are marked as errors per tracer configuration. If error tagging differs from expectations, inspect instrumentation rules before assuming the error disappeared.

Do not sum durations of nested spans to compute total latency: intervals can overlap or nest inside parents. Use the timeline and span boundaries to see which span explains the time.

If you see two separate traces instead of one, check HTTP client/server instrumentation, propagation headers, and any proxy/gateway altering headers along the path. Seeing both service names appear in APM does not prove trace context connected them.

## 8. Troubleshooting stage by stage without changing multiple things at once

| Symptom | First check | Evidence-based remediation |
| --- | --- | --- |
| Agent Pod Pending | Events, resources, taints/node selection | Adjust scope/sizing to match monitored nodes |
| App ImagePullBackOff | Image/digest name, registry, pull credentials | Fix artifact reference or cluster pull permissions |
| Pod mount error | Host directory and Agent presence on node | Check deployment order and mount paths |
| App running, socket `ENOENT` | URL, mount, node, actual socket path | Fix mismatch; confirm Agent created the socket |
| Socket permission denied | UID/GID/mode, security policies | Grant connect access via environment-supported method |
| App missing tracer | Dependency in image and startup command | Rebuild with right artifact/preload and redeploy |
| Metrics present, traces missing | `tracer → socket → Trace Agent` | Troubleshoot APM pipeline separately |
| Agent receives, UI missing data | Site, API key, outbound connectivity, timeframe/filters | Capture submission error evidence and fix that hop |
| Checkout present, inventory missing | Downstream traffic, inventory tracer, context headers | Verify actual calls and instrumentation on both sides |
| CPU/OOM spikes after adding tracer | Requests/limits, restarts, load level | Measure overhead; adjust in lab with baseline comparison |

### 8.1. ENOENT differs from ECONNREFUSED or timeout

A missing path usually points to mount/socket setup. An existing socket file where the receiver isn't listening is a different failure. A network failure on `app → inventory` also differs from `tracer → Agent`; demo HTTP 502 responses tell you nothing about whether telemetry is broken.

Record the exact sanitized error message, timestamp, and emitting process. Fix one hypothesis, then run a short request batch to verify the evidence changes.

### 8.2. Do not use `localhost` or open ports at random

This lab configures UDS, so the tracer needs a `unix://...` URL matching the mount. Adding an arbitrary `DD_AGENT_HOST` variable will not fix a broken UDS URL while `DD_TRACE_AGENT_URL` remains set.

In Node.js configuration, `DD_TRACE_AGENT_URL` overrides host/port when set. [Node.js SDK Configuration](https://docs.datadoghq.com/tracing/trace_collection/library_config/nodejs/).

If choosing TCP instead of UDS, redesign both the receiver and Pod configuration per environment guidance: Agent/node address, port, and network path must align. That is a different transport design, not adding several env vars side-by-side hoping the tracer picks the right one.

### 8.3. Clusters with special restrictions

GKE Autopilot, Fargate, Windows nodes, OpenShift, or strict security policies have different permission and mount models. Follow distribution-specific guides and supported collection modes; a Linux `hostPath` lab does not prove verbatim portability to those platforms.

If using Admission Controller / SSI, verify prerequisites, target namespaces, injected libraries, and whether Pods were recreated. Do not leave a manually installed tracer inside the image and assume extra injection will behave identically to this lab.

### 8.4. Time-boxed debug mode with explicit cleanup

When debug logs are needed, enable them only on the relevant service/instance, recording start time and how to restore prior settings. Logs may include config, addresses, and sensitive details; share only what is needed for troubleshooting.

Once sufficient evidence is gathered, turn off debug mode and re-verify the workload. Never leave verbose collection running indefinitely just because the lab worked.

## 9. Controlled rollout and node-placement tests

### 9.1. Re-verifying after Pod changes

You can scale checkout in the lab if resources allow:

```shell
kubectl scale deployment/checkout-api -n apm-lab --replicas=2
kubectl rollout status deployment/checkout-api -n apm-lab --timeout=180s
kubectl get pods -n apm-lab -o wide
```

Two replicas are not guaranteed to land on two different nodes; inspect actual placement. Never drain shared nodes just to complete an exercise. To test multi-node behavior, plan placement on a lab cluster and verify the Agent on every used node.

`port-forward` to a Service pins to one Pod selected for that session. Thus, a batch of curls through `port-forward` does not prove every replica received traffic. To test each replica, target specific Pods with separate `port-forward` sessions or use an internal lab traffic driver.

Each tested instance must show accurate tags, see its node's socket, and show trace submission evidence. If only an instance on one node fails, inspect that node's config, Agent, and security policies first.

### 9.2. Application versions and rollback

When building a `v2` image, update both the image/digest and `version` labels on the Deployment and Pod template. Tracer env vars pull from the new Pod's labels; verify `DD_VERSION` after rollout rather than inferring from an image tag name.

Before making changes, check revision history:

```shell
kubectl rollout history deployment/checkout-api -n apm-lab
```

If rolling back in the lab, pick a known revision and verify both app behavior and telemetry afterward:

```shell
kubectl rollout undo deployment/checkout-api -n apm-lab --to-revision=<REVISION>
kubectl rollout status deployment/checkout-api -n apm-lab --timeout=180s
```

Never roll back the application to fix an Agent API key or site error. Each change belongs to its own management layer and revision history.

## 10. Completion evidence and managing collection scope

### 10.1. Learner verification record

| Criterion | Required evidence |
| --- | --- |
| Right environment | Context, cluster name, namespaces, and site confirmed |
| Agent ready | Agent workloads healthy on the actual nodes running applications |
| Proper instrumentation | Image/lockfile, preload, tags, and receiver URL match |
| Expected traffic | 200, slow 200, and demo 500 recorded per route |
| End-to-end trace | Representative trace shows both checkout and inventory with expected relationship |
| Tagging | `env`/`service`/`version` accurate across observed sources |
| Fault isolation | Can distinguish workload, SDK–Agent, and Agent–intake errors |
| Resources | Restarts, OOMs, or limits recorded if hit; overhead not ignored |
| Data/cost | Know which features are enabled and avoid unintended collection growth |

Short handoff template:

```text
Context / cluster / site:
Chart and image versions:
Service names / env / version:
Pods and nodes inspected:
Socket path / tracer URL:
Traffic window, timezone, and route results:
Representative trace and verified findings:
Observed workload metrics:
Issues encountered, evidence, and changes tested:
Untested limitations:
Temporary configs restored:
```

Never put Secrets, full environment dumps, or unreviewed raw diagnostics into handoff docs. Links to traces/dashboards also require proper access permissions and clearly stated scopes.

### 10.2. Do not treat trace detail as an absolute request ledger

Sampling, retention, search windows, and span selection affect which trace details appear in Explorer. Use representative traces to explain call paths; for aggregate RED metrics, choose statistical sources with suitable collection and scope contracts.

Do not turn sampling up to 100% or enable all logs just to troubleshoot a socket mount error. Fix the pipeline first, then choose collection levels suited to your operational questions.

### 10.3. Cleaning up the lab according to ownership

Stop the traffic loop and `port-forward` terminal. If namespace `apm-lab` contains only lab resources and you verified that fact, delete the applied manifests:

```shell
kubectl delete -n apm-lab -f workload.yaml
```

Uninstall the Agent release only if it is dedicated to this lab and not serving other workloads:

```shell
helm uninstall dd-lab --namespace datadog-lab
```

Check remaining resources and manage Secrets, images, namespaces, or Datadog-stored data per your team's lab lifecycle. Never delete shared namespaces or CRDs just because a Helm release ended. Uninstalling the Agent also does not erase previously ingested data.

A deployment meets its goal when you can trace a request from the application through the receiver to Datadog, explain the tags and span hierarchy, and know which evidence to check when a hop fails. That is the foundation for scaling to real workloads with appropriate configurations and collection levels.
