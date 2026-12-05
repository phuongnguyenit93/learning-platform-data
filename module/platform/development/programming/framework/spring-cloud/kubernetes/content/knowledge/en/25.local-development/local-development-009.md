# Reproducing Environments from Manifests Without Manual Steps

## Objectives and Scenario

In the **Local Development** chapter of the `SPRING_CLOUD_KUBERNETES` module, an environment can only be shared reliably when others can rebuild it from known inputs. "It works on my machine" is not enough if you previously created a Secret by hand, edited a ConfigMap in a dashboard, granted a RoleBinding with an unrecorded command, or loaded a different image onto the node.

This lesson builds a reproducible local environment for `catalog-app`: a kind cluster, a dedicated namespace, ServiceAccount/RBAC for `DiscoveryClient`, two replicas, a Service, a ConfigMap, a sample Secret, and health probes. Kustomize combines base manifests with local configuration; PowerShell drives the environment provisioning and verification workflow.

After this lesson, you will be able to:

- Identify the full set of inputs required to rebuild a Spring environment on Kubernetes.
- Separate base manifests, environment overlays, and cluster bootstrap steps.
- Generate ConfigMaps/Secrets with consistent references without manually editing names.
- Automate the order of rendering, validating, applying, and waiting for workload readiness.
- Verify reproducibility by rebuilding from a clean cluster while recognizing limits regarding images, data, and external services.

## 1. What Does Reproducible Mean?

The practical goal is that **the same set of inputs produces the same desired configuration and the same verifiable behavior**. Pod names, UIDs, IP addresses, creation timestamps, and ServiceAccount tokens can differ on each rebuild.

The inputs can be described as:

```text
Desired environment
  = manifest version
  + tool versions and cluster configuration
  + pinned image artifact
  + environment configuration
  + Secret provisioning source
  + required dependencies and data
```

| Component | Must declare or record | Must not rely on |
| --- | --- | --- |
| Local cluster | kind version, node image, node count | A pre-tweaked cluster with no history |
| Application image | Artifact, checksum or digest, matching architecture | `latest` tag or a silently overwritten tag |
| Workload | Deployment, Service, replicas, resources, probes | Ad-hoc `kubectl run`, `expose`, `scale` never captured in config source |
| Identity/permissions | ServiceAccount, Role, RoleBinding | Privileges of the author's local `kubectl` account |
| ConfigMap | Source contents and injection method | An unsaved `kubectl edit` |
| Secret | Key/name contract and provisioning workflow | A password existing only on one person's laptop |
| Dependencies | Databases, brokers, CRDs/operators, registries if any | Services "already running" but left undocumented |
| Verification | Readiness conditions and behavioral checks | Merely checking for `Running` status |

Manifests are not database backups. If an application uses PVCs and business data, add backup/restore, migration, or data-seeding workflows. This lab uses a stateless application to focus on configuration and permissions.

## 2. Using Declarative Manifests as the Configuration Source

With declarative management, you describe desired state and use `kubectl apply` to create or update resources. Any changes meant to persist must go back into manifests. This model is described in [Declarative Management of Kubernetes Objects Using Configuration Files](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/).

Distinguish two categories of operations:

- **Defining the environment:** editing files, bumping locked images, changing configuration, changing permissions; these changes must be saved and reviewable.
- **Observing the environment:** inspecting logs, events, EndpointSlices, or `port-forward` for verification; these operations are not the workload's configuration source.

`kubectl apply` is not an atomic transaction across an entire directory. Some resources may already be created before another resource fails. Therefore, the workflow must halt on error, report the failing step, and be safe to rerun after fixing the cause.

```mermaid
flowchart TD
    A[Manifests and locked inputs] --> B[Verify tools and artifacts]
    B --> C[Create or inspect local cluster]
    C --> D[Create namespace]
    D --> E[Render overlay with Kustomize]
    E --> F[Validate against API server]
    F --> G[Apply exact rendered manifest]
    G --> H[Wait for rollout]
    H --> I[Verify HTTP and discovery]
    I --> J[Test clean-cluster rebuild]
```

## 3. Example Structure and Input Prerequisites

Use PowerShell 7, working Docker, and a standardized toolset across the team. This example pins `kind v0.31.0`, `kubectl v1.35.0`, and Kubernetes node `v1.35.0`. This is a concrete illustrative version set, not a requirement to always use the newest release. Built-in Kustomize matches the `kubectl` version.

Practice project file layout:

```text
dev/
  kind.yaml
  image.lock.json
  Start-Local.ps1
  Test-Local.ps1
  bootstrap/
    namespace.yaml
  base/
    kustomization.yaml
    rbac.yaml
    deployment.yaml
    service.yaml
  overlays/
    local/
      kustomization.yaml
      app.env
      .secrets.env.example
      .secrets.env              # generated locally, do not commit
.local/
  catalog-app.tar              # artifact received from build pipeline
  rendered.yaml               # rendered output, do not commit
.gitignore
```

The paths above describe the file set you create in your practice project. The snippets in this lesson do not run or provision cluster resources automatically.

Manifests, scripts, `image.lock.json`, and non-sensitive configuration are version-controlled. The image archive is distributed via artifact storage; large binaries do not belong in Git. Local Secret files and rendered manifests are ignored:

```gitignore
/.local/
/dev/overlays/local/.secrets.env
```

### 3.1. Cluster Configuration

File `dev/kind.yaml`:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
    image: kindest/node:v1.35.0@sha256:452d707d4862f52530247495d180205e029056831160e22870e37e3f6c1ac31f
```

The digest above belongs to the node image published for [kind v0.31.0](https://github.com/kubernetes-sigs/kind/releases/tag/v0.31.0). Pinning both the kind version and the node image prevents creating a cluster tomorrow with different defaults. The host machine must meet Docker and node image prerequisites, including matching architecture and cgroup environment.

The cluster name is `sck-repro`; the context used by scripts is `kind-sck-repro`. Every `kubectl` command in the workflow specifies the context explicitly rather than relying on the terminal window's current context.

### 3.2. Separate Bootstrap Namespace

File `dev/bootstrap/namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-repro-local
  labels:
    app.kubernetes.io/part-of: sck-repro
```

The Namespace is applied before namespaced resources. Setting `namespace:` in Kustomize only assigns namespaces to resources; it does not create the Namespace object itself. Separating this step also avoids server-side dry-run failures against a nonexistent namespace.

## 4. Application Image Contract

The image `catalog-app:repro-001` is an input to this lab. It is built from a pinned application commit with compatible Spring Boot/Spring Cloud BOM versions locked in the build pipeline. You do not need to modify application code every time you rebuild the environment.

The image must provide:

- HTTP on port `8080`, runnable as a non-root user.
- Spring Web, Actuator, and `spring-cloud-starter-kubernetes-fabric8`.
- `DiscoveryClient` reading only the current namespace via EndpointSlices.
- A `/demo` endpoint returning the message, namespace, credential-configured status, and discovered Service names.
- `/actuator/health/liveness` and `/actuator/health/readiness`.

Do not substitute `spring-cloud-starter-kubernetes-discoveryclient` for the Fabric8 starter in this example: that starter is for the HTTP Discovery Server model. The choices are outlined in the [DiscoveryClient documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/discovery-client.html).

A minimal controller placed in a package scanned by the Spring Boot application:

```java
package example.catalog;

import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DemoController {
    private final DiscoveryClient discovery;
    private final String message;
    private final String namespace;
    private final boolean credentialConfigured;

    public DemoController(
            DiscoveryClient discovery,
            @Value("${lab.message}") String message,
            @Value("${POD_NAMESPACE}") String namespace,
            @Value("${demo.api-key}") String apiKey) {
        if (apiKey.isBlank()) {
            throw new IllegalArgumentException("Demo credential is required");
        }
        this.discovery = discovery;
        this.message = message;
        this.namespace = namespace;
        this.credentialConfigured = true;
    }

    @GetMapping("/demo")
    public Map<String, Object> demo() {
        return Map.of(
                "message", message,
                "namespace", namespace,
                "credentialConfigured", credentialConfigured,
                "services", discovery.getServices());
    }
}
```

The application has a `@SpringBootApplication` class and may declare `@EnableDiscoveryClient` per the selected starter configuration. The credential value is not returned in the response; the boolean field only proves the app received a non-blank value, not that an external service accepts it.

`application.yml` packaged inside the image:

```yaml
spring:
  application:
    name: catalog-app
  cloud:
    kubernetes:
      client:
        namespace: ${POD_NAMESPACE}
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - ${POD_NAMESPACE}
        use-endpoint-slices: true
        include-not-ready-addresses: false
      config:
        enabled: false
      secrets:
        enabled: false

server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

The ConfigMap and Secret in this lesson are passed via environment variables; the app does not use Kubernetes Config Data import to read them via the API. Those two mechanisms have different permission requirements.

## 5. Base Manifests: Identity, Workload, and Service

### 5.1. Identity and RBAC

File `dev/base/rbac.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-app
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-discovery
rules:
  - apiGroups: [""]
    resources: ["services", "pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-discovery
subjects:
  - kind: ServiceAccount
    name: catalog-app
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-discovery
```

The overlay sets the namespace on the objects and on the ServiceAccount subject. After rendering, verify the subject points to `catalog-app` in `sck-repro-local`.

This is a namespace-scoped read permission set for discovery and Pod inspection. Do not grant `cluster-admin`, wildcards, or Secret read permissions just to get discovery working. RBAC is additive; a narrow Role does not revoke broader permissions granted by another binding. See [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 5.2. Deployment

File `dev/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-app
  labels:
    app.kubernetes.io/part-of: sck-repro
spec:
  replicas: 1
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: catalog-app
  template:
    metadata:
      labels:
        app: catalog-app
    spec:
      serviceAccountName: catalog-app
      automountServiceAccountToken: true
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
      containers:
        - name: app
          image: catalog-app:base
          imagePullPolicy: IfNotPresent
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: catalog-settings
          env:
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: DEMO_API_KEY
              valueFrom:
                secretKeyRef:
                  name: catalog-demo-secret
                  key: DEMO_API_KEY
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
```

Memory limits and JVM memory usage must be verified with the actual image. The values above are a starting point for a small lab app, not a general performance tuning profile.

`serviceAccountName` lives in the Pod template; it is part of what must be reproduced alongside the Deployment. Tokens are provisioned for Pods by Kubernetes, never committed to Git or baked into images.

### 5.3. Base Service and Kustomization

File `dev/base/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-app
  labels:
    app.kubernetes.io/part-of: sck-repro
spec:
  type: ClusterIP
  selector:
    app: catalog-app
  ports:
    - name: http
      port: 8080
      targetPort: http
```

File `dev/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - rbac.yaml
  - deployment.yaml
  - service.yaml
```

The base holds shared components without pinning a specific namespace. It relies on an overlay to supply the ConfigMap, Secret, and matching image; do not apply the base alone and patch in missing pieces by hand.

## 6. Local Overlay and Reproducible Configuration

File `dev/overlays/local/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: sck-repro-local
resources:
  - ../../base
images:
  - name: catalog-app
    newName: catalog-app
    newTag: repro-001
replicas:
  - name: catalog-app
    count: 2
configMapGenerator:
  - name: catalog-settings
    envs:
      - app.env
secretGenerator:
  - name: catalog-demo-secret
    type: Opaque
    envs:
      - .secrets.env
generatorOptions:
  disableNameSuffixHash: false
  labels:
    app.kubernetes.io/part-of: sck-repro
```

File `dev/overlays/local/app.env`:

```dotenv
LAB_MESSAGE=manifest-v1
```

File `dev/overlays/local/.secrets.env.example`:

```dotenv
DEMO_API_KEY=local-demo-only
```

The sample value above is intentionally public and is not a credential for any real system. The local script copies the example file if `.secrets.env` does not exist yet, so learners do not have to remember to run `kubectl create secret` manually before every rebuild.

For real Secrets, replace that provisioning step with an explicit source such as a secrets manager, CI, or an operator. The workflow must fail if required values are missing rather than silently falling back to sample credentials in real environments. Never commit a real `.secrets.env`. Base64 inside Secrets is not security encryption.

### How Content Hashing Ties Config Changes to Rollouts

Kustomize appends a content-based hash suffix to generated names and updates recognized references in the Deployment. For example, `catalog-settings` renders as something like `catalog-settings-<hash>`; you do not type that suffix into the base manifest manually. See [Kustomize and Generators](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

When `app.env` changes:

1. The ConfigMap renders with a new hashed name.
2. The `envFrom.configMapRef.name` reference in the Pod template changes.
3. The Deployment spins up new replicas matching that configuration.
4. New containers receive the updated environment variables.

Secret generators follow the same naming behavior; see [Managing Secrets Using Kustomize](https://kubernetes.io/docs/tasks/configmap-secret/managing-secret-using-kustomize/).

This mechanism creates a new configuration object and rolls out the referencing workload. It does not mutate environment variables of live containers and is not hot reload. Do not disable the hash suffix just to make ConfigMap names look shorter and then expect Pods to pick up new values automatically.

## 7. Locking the Image Artifact, Not Just the Tag Name

A manifest with a fixed tag is still insufficient if that tag gets overwritten. When using a registry, prefer referencing images by digest. A digest identifies image content, whereas a tag is mutable; see [Kubernetes Images documentation](https://kubernetes.io/docs/concepts/containers/images/).

To keep this local example independent of a private registry, distribute the image as an archive alongside a lockfile. In your artifact-creation step, after building the right `catalog-app:repro-001` image, run from the project root:

```powershell
$ErrorActionPreference = 'Stop'
$labImageRef = 'catalog-app:repro-001'
New-Item -ItemType Directory -Path .\.local -Force | Out-Null

docker save --output .\.local\catalog-app.tar $labImageRef
if ($LASTEXITCODE -ne 0) { throw 'Image archive creation failed' }

$labImageId = docker image inspect --format '{{.Id}}' $labImageRef
if ($LASTEXITCODE -ne 0) { throw 'Image inspection failed' }

[ordered]@{
    schemaVersion = 1
    image = $labImageRef
    imageId = ([string]$labImageId).Trim()
    archiveSha256 = (Get-FileHash -LiteralPath .\.local\catalog-app.tar -Algorithm SHA256).Hash.ToLowerInvariant()
} | ConvertTo-Json | Set-Content -LiteralPath .\dev\image.lock.json -Encoding utf8
```

Commit `dev/image.lock.json` alongside the manifest version; distribute the matching archive to anyone rebuilding the environment. The archive checksum validates the distributed file; `imageId` validates the Docker image once loaded. This `imageId` must not be confused with a registry manifest digest to paste into Kubernetes' `image:` field.

Someone rebuilding the environment simply places the received artifact at `.local/catalog-app.tar`. The script verifies it, loads the archive into Docker, and loads it into the kind node. There is no implicit assumption that the image "was already left on the node from yesterday." Image loading is documented in [kind Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/#loading-an-image-into-your-cluster).

When releasing a new application version, bump the tag and update both the overlay and lockfile together with the artifact. Never swap the archive contents while leaving the old lockfile unchanged. This workflow reuses a specific built artifact; it does not claim every recompilation from the same source yields bit-for-bit identical binaries.

## 8. Repeatable Environment Provisioning Script

File `dev/Start-Local.ps1`:

```powershell
#requires -Version 7.0
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false

function Invoke-Checked {
    param(
        [string]$Command,
        [string[]]$Arguments
    )
    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Command failed with exit code $LASTEXITCODE"
    }
}

$projectRoot = Split-Path -Parent $PSScriptRoot
$clusterName = 'sck-repro'
$contextName = 'kind-sck-repro'
$namespaceName = 'sck-repro-local'
$overlayPath = Join-Path $PSScriptRoot 'overlays/local'
$kindConfig = Join-Path $PSScriptRoot 'kind.yaml'
$namespaceManifest = Join-Path $PSScriptRoot 'bootstrap/namespace.yaml'
$lockPath = Join-Path $PSScriptRoot 'image.lock.json'
$archivePath = Join-Path $projectRoot '.local/catalog-app.tar'
$renderedPath = Join-Path $projectRoot '.local/rendered.yaml'

foreach ($toolName in @('docker', 'kind', 'kubectl')) {
    Get-Command $toolName -ErrorAction Stop | Out-Null
}

$kindVersion = Invoke-Checked -Command kind -Arguments @('version')
if (($kindVersion -join ' ') -notmatch '^kind v0\.31\.0(\s|$)') {
    throw 'This lab requires kind v0.31.0'
}

$clientVersionText = Invoke-Checked -Command kubectl -Arguments @('version', '--client', '-o', 'json')
$clientVersion = ($clientVersionText -join "`n") | ConvertFrom-Json
if ($clientVersion.clientVersion.gitVersion -ne 'v1.35.0') {
    throw 'This lab requires kubectl v1.35.0'
}
Invoke-Checked -Command docker -Arguments @('info') | Out-Null

foreach ($requiredPath in @($kindConfig, $namespaceManifest, $lockPath, $archivePath)) {
    if (-not (Test-Path -LiteralPath $requiredPath -PathType Leaf)) {
        throw "Required input is missing: $requiredPath"
    }
}

$imageLock = Get-Content -LiteralPath $lockPath -Raw | ConvertFrom-Json
if ($imageLock.schemaVersion -ne 1 -or $imageLock.image -ne 'catalog-app:repro-001') {
    throw 'Image lock and local overlay must identify catalog-app:repro-001'
}
if ($imageLock.imageId -notmatch '^sha256:[0-9a-f]{64}$' -or
    $imageLock.archiveSha256 -notmatch '^[0-9a-f]{64}$') {
    throw 'Invalid image lock format'
}
$archiveHash = (Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash
if ($archiveHash -ne $imageLock.archiveSha256) {
    throw 'Image archive checksum does not match image.lock.json'
}

Invoke-Checked -Command docker -Arguments @('load', '--input', $archivePath) | Out-Host
$loadedImageId = Invoke-Checked -Command docker -Arguments @('image', 'inspect', '--format', '{{.Id}}', $imageLock.image)
if (($loadedImageId -join '').Trim() -ne $imageLock.imageId) {
    throw 'Loaded image ID does not match the lock'
}

$secretInput = Join-Path $overlayPath '.secrets.env'
if (-not (Test-Path -LiteralPath $secretInput -PathType Leaf)) {
    $secretExample = Join-Path $overlayPath '.secrets.env.example'
    Copy-Item -LiteralPath $secretExample -Destination $secretInput
}

$clusters = @(Invoke-Checked -Command kind -Arguments @('get', 'clusters'))
if ($clusters -notcontains $clusterName) {
    Invoke-Checked -Command kind -Arguments @('create', 'cluster', '--name', $clusterName, '--config', $kindConfig, '--wait', '180s') | Out-Host
}

Invoke-Checked -Command kubectl -Arguments @('--context', $contextName, 'wait', '--for=condition=Ready', 'nodes', '--all', '--timeout=180s') | Out-Host
$serverVersionText = Invoke-Checked -Command kubectl -Arguments @('--context', $contextName, 'version', '-o', 'json')
$serverVersion = ($serverVersionText -join "`n") | ConvertFrom-Json
if ($serverVersion.serverVersion.gitVersion -ne 'v1.35.0') {
    throw 'Existing cluster has an unexpected Kubernetes version'
}
$nodesText = Invoke-Checked -Command kubectl -Arguments @('--context', $contextName, 'get', 'nodes', '-o', 'json')
$nodes = ($nodesText -join "`n") | ConvertFrom-Json
if (@($nodes.items).Count -ne 1) {
    throw 'This lab expects exactly one node'
}

Invoke-Checked -Command kind -Arguments @('load', 'image-archive', $archivePath, '--name', $clusterName) | Out-Host
Invoke-Checked -Command kubectl -Arguments @('--context', $contextName, 'apply', '-f', $namespaceManifest) | Out-Host

Invoke-Checked -Command kubectl -Arguments @('kustomize', $overlayPath, '--output', $renderedPath)
Invoke-Checked -Command kubectl -Arguments @('--context', $contextName, 'apply', '--dry-run=server', '-f', $renderedPath) | Out-Host

& kubectl --context $contextName diff -f $renderedPath
$diffExit = $LASTEXITCODE
if ($diffExit -notin @(0, 1)) {
    throw "kubectl diff failed with exit code $diffExit"
}

Invoke-Checked -Command kubectl -Arguments @('--context', $contextName, 'apply', '-f', $renderedPath) | Out-Host
Invoke-Checked -Command kubectl -Arguments @('--context', $contextName, '-n', $namespaceName, 'rollout', 'status', 'deployment/catalog-app', '--timeout=300s') | Out-Host

& (Join-Path $PSScriptRoot 'Test-Local.ps1')
Write-Host 'LOCAL_ENVIRONMENT=READY'
```

Key design choices in the script:

- Validate inputs before deploying; an archive with a mismatched checksum is never loaded into the cluster.
- Create the cluster only when missing. For an existing cluster, check server version and node count; note that this does not prove all cluster internals are untouched.
- Never alter app permissions with ad-hoc commands. ServiceAccount and RBAC live inside the rendered manifest.
- Render once and use that exact file for validation and apply, avoiding discrepancies between steps.
- Stop on native command failures; handle `kubectl diff` according to its convention (`0` = no diff, `1` = diff found, any other code = error). See [kubectl diff](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_diff/).
- Wait for rollout completion before testing behavior instead of using a fixed sleep and guessing the app is up.

`rendered.yaml` contains base64-encoded Secret data and `kubectl diff` may display it. This example uses only dummy Secrets; when switching to real values, control access to rendered files and diff output, and never push them to public logs or Git.

A successful `apply --dry-run=server` only validates the request against the API/admission controllers at that moment. It does not run the image, verify the app's runtime credentials against the API, or replace a smoke test.

## 9. Environment Verification Script

File `dev/Test-Local.ps1` below checks replicas, ServiceAccount assignment, permission boundaries, and live endpoints. It opens `port-forward` in the background and cleans up the process it started, even if checks fail.

```powershell
#requires -Version 7.0
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false

$projectRoot = Split-Path -Parent $PSScriptRoot
$contextName = 'kind-sck-repro'
$namespaceName = 'sck-repro-local'
$accountName = 'system:serviceaccount:sck-repro-local:catalog-app'

$deploymentText = & kubectl --context $contextName -n $namespaceName get deployment catalog-app -o json
if ($LASTEXITCODE -ne 0) { throw 'Cannot read Deployment' }
$deployment = ($deploymentText -join "`n") | ConvertFrom-Json
if ($deployment.spec.replicas -ne 2 -or $deployment.status.readyReplicas -ne 2) {
    throw 'Expected two ready replicas'
}

$podsText = & kubectl --context $contextName -n $namespaceName get pods -l app=catalog-app -o json
if ($LASTEXITCODE -ne 0) { throw 'Cannot read Pods' }
$podList = ($podsText -join "`n") | ConvertFrom-Json
$activePods = @($podList.items | Where-Object { -not $_.metadata.deletionTimestamp })
if ($activePods.Count -ne 2) { throw 'Expected two active Pods' }
foreach ($pod in $activePods) {
    if ($pod.spec.serviceAccountName -ne 'catalog-app') {
        throw 'A Pod is using the wrong ServiceAccount'
    }
}

$allowResult = & kubectl --context $contextName auth can-i list services -n $namespaceName --as=$accountName
if ($LASTEXITCODE -ne 0 -or ([string]$allowResult).Trim() -ne 'yes') {
    throw 'ServiceAccount cannot list Services, or impersonation is unavailable'
}
$denyResult = & kubectl --context $contextName auth can-i get secrets -n $namespaceName --as=$accountName
$denyExit = $LASTEXITCODE
if ($denyExit -ne 1 -or ([string]$denyResult).Trim() -ne 'no') {
    throw 'Expected Secret API access to be denied'
}

$appEnvPath = Join-Path $PSScriptRoot 'overlays/local/app.env'
$messageLines = @(Get-Content -LiteralPath $appEnvPath | Where-Object { $_ -cmatch '^LAB_MESSAGE=' })
if ($messageLines.Count -ne 1) { throw 'Expected exactly one LAB_MESSAGE input' }
$expectedMessage = $messageLines[0].Substring('LAB_MESSAGE='.Length)

$stdoutPath = Join-Path $projectRoot '.local/port-forward.stdout.log'
$stderrPath = Join-Path $projectRoot '.local/port-forward.stderr.log'
$forwardProcess = $null
try {
    $forwardProcess = Start-Process -FilePath 'kubectl' -ArgumentList @(
        '--context', $contextName,
        '-n', $namespaceName,
        'port-forward', 'service/catalog-app', '18080:8080',
        '--address=127.0.0.1'
    ) -PassThru -WindowStyle Hidden -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath

    $deadline = [DateTime]::UtcNow.AddSeconds(30)
    $passed = $false
    $lastProbeError = 'No matching response received'
    do {
        if ($forwardProcess.HasExited) {
            throw "Port-forward exited; inspect $stderrPath"
        }
        try {
            $health = Invoke-RestMethod 'http://127.0.0.1:18080/actuator/health/readiness' -TimeoutSec 2
            $demo = Invoke-RestMethod 'http://127.0.0.1:18080/demo' -TimeoutSec 2
            if ($health.status -eq 'UP' -and
                $demo.namespace -eq $namespaceName -and
                $demo.message -ceq $expectedMessage -and
                $demo.credentialConfigured -eq $true -and
                $demo.services -contains 'catalog-app') {
                $passed = $true
                break
            }
            $lastProbeError = 'Response did not match manifest inputs'
        }
        catch {
            $lastProbeError = $_.Exception.Message
        }
        Start-Sleep -Milliseconds 500
    } while ([DateTime]::UtcNow -lt $deadline)

    if ($forwardProcess.HasExited) { throw 'Port-forward stopped during the test' }
    if (-not $passed) { throw "Smoke test failed: $lastProbeError" }
    Write-Host 'SMOKE_TEST=PASS'
}
finally {
    if ($null -ne $forwardProcess -and -not $forwardProcess.HasExited) {
        Stop-Process -Id $forwardProcess.Id -ErrorAction SilentlyContinue
    }
}
```

This script targets Windows/PowerShell 7. Port `18080` must be free. `kind` provides an admin `kubeconfig` for the local cluster, allowing impersonation checks to run in the lab. In restricted environments, distinguish an impersonation-denied error from the ServiceAccount lacking resource permissions.

The `get secrets = no` check is still consistent with the application receiving `DEMO_API_KEY`: kubelet injects the Secret per the Pod spec, and the app does not read Secrets via the Kubernetes API. The HTTP check here proves the credential was supplied per the demo contract; it does not verify whether an API key is accepted by a real external service.

Liveness/readiness are lifecycle signals, whereas `/demo` additionally checks configuration and `DiscoveryClient`. Do not put discovery queries into a liveness probe and let transient control-plane glitches restart the whole application.

Run the workflow from the project root directory:

```powershell
pwsh -NoProfile -File .\dev\Start-Local.ps1
```

A successful run must print both `SMOKE_TEST=PASS` and `LOCAL_ENVIRONMENT=READY`. If an artifact is missing, tool versions mismatch, a Secret lacks required keys, or the workload is not ready, the workflow must fail loudly instead of printing a generic success banner.

## 10. Rerunning and Rebuilding Are Two Different Tests

### 10.1. Rerunning Against an Existing Environment

Run `Start-Local.ps1` a second time with the same manifests, archive, and Secret inputs. Expected behavior:

- No extra cluster or differently named Deployment is created.
- No manual recreation of Secrets or RoleBindings is required.
- ConfigMap/Secret references remain unchanged when source contents have not changed.
- The workload still has two ready replicas and the smoke test still passes.

You can inspect generation and replicas before/after:

```powershell
kubectl --context kind-sck-repro -n sck-repro-local get deployment catalog-app -o custom-columns='NAME:.metadata.name,GENERATION:.metadata.generation,READY:.status.readyReplicas'
```

Do not inject a random timestamp into the Pod template on every run just to force restarts. Doing so makes every apply trigger a rollout even when inputs did not change.

Idempotent reruns do not mean every command is read-only. The script still converges state via apply, loads artifacts, and verifies status; what you avoid is unintended side effects or requiring humans to patch a missing step.

### 10.2. Rebuilding from a Clean Cluster

A long-lived cluster may be hiding resources missing from your manifests. A stronger test is deleting the lab cluster and rebuilding from saved inputs.

Perform this only on the `sck-repro` local cluster dedicated to this lesson; the command below deletes that entire cluster and all data inside it:

```powershell
kind delete cluster --name sck-repro
if ($LASTEXITCODE -ne 0) { throw 'Local cluster deletion failed' }

pwsh -NoProfile -File .\dev\Start-Local.ps1
if ($LASTEXITCODE -ne 0) { throw 'Clean recreation failed' }
```

Even better, test from a fresh checkout, the pinned toolset, and the checksum-verified archive. When using sample Secrets, the script should generate local inputs from the example file automatically. When using real Secrets, the Secret provisioning source must follow the documented workflow rather than relying on an undocumented file sitting on an old machine.

The outputs to compare are image versions, replicas, configuration, identity/permissions, and HTTP/discovery behavior. Do not expect Pod names, UIDs, IPs, or token values to match the previous run.

The script only validates a subset of properties on an existing cluster. It does not detect arbitrary manual changes to CNI, admission controllers, or node configuration. Therefore, "rerun succeeded" cannot replace "rebuild from a clean cluster succeeded."

## 11. Configuration Changes and Handling Drift

### 11.1. Changing Through the Configuration Source

Update `dev/overlays/local/app.env` to:

```dotenv
LAB_MESSAGE=manifest-v2
```

Rerun the script. Kustomize generates a new ConfigMap, the Pod template points to the new name, and the Deployment rolls out. `Test-Local.ps1` reads the expected value directly from `app.env`, verifying the new message without a second hardcoded config file to update manually.

Do not merely run `kubectl edit configmap` and call a refresh endpoint. Environment variables of a running process do not automatically update when a ConfigMap changes. This property is documented in the [ConfigMap documentation](https://kubernetes.io/docs/concepts/configuration/configmap/).

When a change is meant to last, edit the source, inspect the diff, deploy, and commit the matching version. The rendered manifest is an inspection output; it does not replace overlay source files.

### 11.2. Inducing Intentional Drift to Observe Convergence

To see what happens when someone mutates live state, try a temporary experiment in the lab cluster:

```powershell
kubectl --context kind-sck-repro -n sck-repro-local scale deployment/catalog-app --replicas=3
kubectl --context kind-sck-repro -n sck-repro-local get deployment catalog-app

pwsh -NoProfile -File .\dev\Start-Local.ps1
```

Here, `scale` intentionally introduces drift for testing, not as a normal setup step. The local manifest still declares two replicas, so the next apply brings the workload back to that configuration.

`apply` does not continuously watch Git files. Between script runs, a live mutation can persist. If you need continuous automated drift detection and reconciliation, use a GitOps workflow or an appropriate controller with clearly defined field ownership. Do not let multiple tools manage the same field unintentionally.

### 11.3. Resources Removed from Manifests Do Not Vanish Automatically

When ConfigMap/Secret hashes change, old objects can remain in the namespace. Standard `kubectl apply` does not automatically delete every resource omitted from the new input.

Implications:

- Do not treat a successful apply as proof that the namespace has no leftover resources.
- Do not assume `kubectl delete -k` against the current overlay knows all hashed names from older revisions.
- Establish policies for retaining old configs, rollbacks, and cleaning up resources by inventory/ownership.
- In a completely isolated lab, recreating the cluster is a clean verification and clears leftovers. In shared environments, never substitute unscoped bulk deletions.

If you want to permanently remove a workload, removing source files must be paired with controlled deletion or inventory-managed reconciliation. Before using prune flags, understand the exact selector scope and which resources the workflow owns.

## 12. Choosing Spring Cloud Kubernetes Features by Goal

| Component | Decision in this example | When to expand? |
| --- | --- | --- |
| `DiscoveryClient` | Fabric8 and EndpointSlices in a single namespace | When the app needs a `ServiceInstance` list or Kubernetes metadata |
| ConfigMap | Generated by Kustomize from file, injected via env | Only enable ConfigMap API reads when the app truly needs API-based loading |
| Secret | Generator and `secretKeyRef`, dummy credentials locally | Swap value provisioning for a real secret management workflow when needed |
| Spring Cloud LoadBalancer | Omitted for a Service-list read test | Needed for client-side instance selection; document instance source and test call paths |
| Configuration Watcher | Not deployed; updates via rollout | Needed when requirements demand change detection and refreshing live configs |
| Pod health | Startup, readiness, and liveness declared | Add business-aware readiness conditions while avoiding restarts on transient dependency blips |

If you deploy Configuration Watcher, it must also be part of the environment definition: image, Deployment, ServiceAccount/RBAC, watched namespaces/labels, and notification path to the application. Choosing HTTP refresh versus Spring Cloud Bus also pulls in management endpoints or a message broker. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Do not deploy Watcher simply because you use ConfigMaps. Hash-based rollouts already satisfy this lesson's configuration update goal. Likewise, an application that calls services solely via DNS may not need `DiscoveryClient` or API read permissions; when dropping that feature, remove both dependent code and unneeded permissions/token mounts.

## 13. Dependencies to Add as Environments Grow

A complete script for a stateless app does not automatically solve these cases:

| Dependency | What must be added to the workflow |
| --- | --- |
| Database | Instance provisioning, credentials, schema migrations, seed data, and readiness checks |
| PVC | StorageClass/provisioner, retention policies, backup/restore if needed |
| CRD/operator | Install the exact CRD version, wait until established, wait for controller readiness before creating Custom Resources |
| Secret controller | Install controller/permissions first, wait for Secrets and required keys to materialize before verifying workloads |
| Private registry | Node-accessible address, certificates, and `imagePullSecret` or matching registry identity |
| `NetworkPolicy` | Manifest policies plus an enforcing CNI, allowing DNS/API/dependency paths |
| Ingress or TLS | Controller, routes, hostnames, certificates, and access path from dev machines |

Do not replace controller readiness conditions with fixed sleeps. Also do not assume every resource type exposes a `Ready` condition; check the exact API and status exposed by that controller.

Source manifests must not retain runtime fields copied verbatim from `kubectl get -o yaml`, such as `uid`, `resourceVersion`, `creationTimestamp`, `managedFields`, and `status`. When turning an existing resource into source manifests, keep the configuration intent and strip server-managed fields; inspect rendered output before deploying into a clean environment.

## 14. Diagnosing a Failed Rebuild

| Symptom | Common root cause | Where to check |
| --- | --- | --- |
| Node fails to create | Docker not running or incompatible with node image environment | Inspect `docker info`, cluster creation logs, and tool versions |
| Archive checksum error | Wrong artifact or modified file | Match the exact archive and `image.lock.json` pair; never bypass the check |
| Image runs on machine A, fails on machine B | Architecture mismatch, missing artifact, or image not loaded onto node | Check architecture, artifact lock, and image load step |
| Kustomize cannot read Secret input | `.secrets.env` missing or wrong path | Check local Secret provisioning; keep generator inputs readable within overlay scope |
| Namespace does not exist | Workload applied or server dry-run executed before bootstrap | Run workflow in order; never create a manual namespace outside source |
| `CreateContainerConfigError` | Missing Secret/ConfigMap or referenced key | Check Events, rendered names, and required keys |
| Discovery reports `403` | RoleBinding subject/namespace mismatch or missing API resource permissions | Cross-check rendered manifest, Pod identity, and denied request |
| Zero instances despite existing Service | Selector, unready Pods, permissions, or EndpointSlice data | Compare labels, probe status, and EndpointSlices |
| Rollout times out | Startup failure, insufficient resources, or failing probes | Check Events, current logs, and `--previous` logs if restarted |
| HTTP test fails to connect | Local port occupied or `port-forward` not running | Check `port-forward` logs in `.local`; do not jump to blaming RBAC |
| First run worked, clean rebuild fails | Manual dependencies were created on the old cluster | Compare inventories; add missing resources and provisioning inputs |

Observation commands that do not mutate configuration sources:

```powershell
kubectl --context kind-sck-repro -n sck-repro-local get pods -l app=catalog-app
kubectl --context kind-sck-repro -n sck-repro-local describe deployment catalog-app
kubectl --context kind-sck-repro -n sck-repro-local get events --sort-by=.lastTimestamp
kubectl --context kind-sck-repro -n sck-repro-local get endpointslices -l kubernetes.io/service-name=catalog-app -o yaml
kubectl --context kind-sck-repro -n sck-repro-local logs -l app=catalog-app --all-containers=true --tail=100
```

Do not keep raising timeouts to mask missing resources or wrong permissions. For `Forbidden` errors, extract the exact identity, namespace, API group, resource, and verb from the error message to fix RBAC sources.

## 15. Lesson Completion Criteria

An environment meets the goal when:

- A fresh checkout with declared inputs brings up the cluster and workload without `kubectl edit`, manual Secret creation, or manual permission grants.
- The script catches mismatched artifacts/tools, stops on error, and reports ready only after checks pass.
- Both Pods use the right ServiceAccount; discovery works within the selected namespace while Secret API reads remain denied.
- Changing configuration in source triggers an appropriate rollout without remembering hidden manual restart commands.
- Rerunning with the same inputs does not duplicate workloads; rebuilding from a clean cluster still passes the smoke test.
- Anything not yet automated, such as database data or external services, is documented explicitly with its own workflow when added.

To self-assess, try explaining why saving only the Deployment is insufficient, why a fixed tag can still change contents, and why `Running` status does not prove the environment works properly. Then rebuild the lab cluster from scratch and record verification results under the same conditions rather than patching an old cluster until it happens to work.
