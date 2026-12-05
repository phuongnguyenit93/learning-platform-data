# Consolidating Manifests, Tests, and Operational Evidence

## Objectives and Handover Deliverables

The final hands-on project needs to produce a handover package that someone else can redeploy, re-run tests against, and understand why results are accepted. A screenshot of Pods in Running state or a single successful HTTP call is insufficient to prove discovery, configuration, permissions, and recovery all work properly.

In the **SPRING_CLOUD_KUBERNETES** module, the deliverables for this lesson consist of:

- Application source code and pinned dependency versions.
- Source manifests alongside the rendered output used for deployment.
- Test scenarios with inputs, expectations, and pass criteria.
- Evidence tied to image, cluster, Pod, configuration, and timestamps.
- Lab state recovery steps and untested limitations.

The commands are instructions for you to run in a **dedicated lab cluster**, not pre-executed empirical results. Only mark PASS after obtaining real evidence.

## 1. Locking Down Architecture and Test Scope

The lab uses a single Java image running with two profiles:

~~~mermaid
flowchart LR
    U[Tester via port-forward] --> C[demo-client]
    C --> D[DiscoveryClient]
    D --> K[Kubernetes API: Service and EndpointSlice]
    C --> L[Spring Cloud LoadBalancer - POD]
    L --> B1[catalog-api Pod A]
    L --> B2[catalog-api Pod B]
    M[ConfigMap revision] --> C
    S[Dummy Secret] --> C
~~~

| Component | Lab Choice | Required Evidence |
| --- | --- | --- |
| Discovery | Fabric8, EndpointSlice, single namespace | Instances inside JVM match Ready backends |
| LoadBalancer | POD mode, calling by service ID | Responses span multiple backend Pods |
| ConfigMap | Loaded via API at startup | Revision in app matches deployment round |
| Secret | Dummy value, read via API | Required property present; value never exposed |
| Configuration updates | Controlled rollout | Before/after restart and rollback plan |
| Health | Spring Boot startup/readiness/liveness | Probes pass and EndpointSlice state aligns |
| Configuration Watcher | Not deployed in baseline | Explicitly note hot refresh is untested |
| Leader election | Not needed for lab HTTP app | No related libraries or permissions added |

Spring Cloud Kubernetes LoadBalancer's POD mode uses DiscoveryClient to fetch instances. Do not treat a single Service DNS call as standalone proof that this LoadBalancer branch works. See [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html).

Illustrative version matrix: JDK 21, Spring Boot 3.5.3, Spring Cloud BOM 2025.0.3, Spring Cloud Kubernetes 3.3.3. Check [BOM at tag 2025.0.3](https://github.com/spring-cloud/spring-cloud-release/blob/v2025.0.3/spring-cloud-dependencies/pom.xml). When using another set, record actual versions and re-verify properties.

## 2. Organizing the Handover Package

~~~text
sck-evidence/
  pom.xml
  Dockerfile
  src/main/java/example/evidence/
    EvidenceApplication.java
    BackendController.java
    ClientConfiguration.java
    ClientController.java
  src/main/resources/
    application.yaml
    application-client.yaml
  manifests/base/
    kustomization.yaml
    namespace.yaml
    access.yaml
    configuration.yaml
    workloads.yaml
  evidence/<run-id>/
    versions.json
    dependencies.txt
    rendered-r1.yaml
    rendered-r1.sha256.txt
    rollout.txt
    pods.txt
    images.json
    endpointslices.json
    ready-backends.json
    config-r1.json
    instances.json
    calls.csv
    fault-results.csv
    config-r2.json
    config-rollback.json
    client.log
    backend.log
    results.csv
  RUNBOOK.md
~~~

The evidence directory is created per run by the lab executor rather than reusing one shared name and overwriting old evidence. Filenames follow a convention linking outputs to tests.

The manifest containing a Secret in this lesson holds only dummy data. For real systems, use a handover variant stripped of secret values or a Secret-reference mechanism; never bundle real credentials into rendered manifests or logs.

## 3. Minimal Reference Application

If you already have an application exposing equivalent endpoints, you can keep existing code and map tests to its contract. The sample below makes the lab self-contained without needing external services.

### 3.1. Dependencies and Image

`pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.3</version>
        <relativePath/>
    </parent>
    <groupId>example</groupId>
    <artifactId>sck-evidence</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <properties>
        <java.version>21</java.version>
    </properties>
    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.cloud</groupId>
                <artifactId>spring-cloud-dependencies</artifactId>
                <version>2025.0.3</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-kubernetes-fabric8-loadbalancer</artifactId>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`Dockerfile`:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/sck-evidence-0.0.1-SNAPSHOT.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Using the same image for both profiles keeps evidence focused on deployment behavior. Local tags do not replace immutable digests in real deployment handovers.

### 3.2. Application and Backend

`EvidenceApplication.java`:

~~~java
package example.evidence;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class EvidenceApplication {

    public static void main(String[] args) {
        SpringApplication.run(EvidenceApplication.class, args);
    }
}
~~~

`BackendController.java`:

~~~java
package example.evidence;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("backend")
public class BackendController {

    private static final Logger log =
            LoggerFactory.getLogger(BackendController.class);

    private final String pod;

    public BackendController(@Value("${POD_NAME:local}") String pod) {
        this.pod = pod;
    }

    @GetMapping("/api/id")
    public BackendReply identity(
            @RequestHeader(value = "X-Request-Id", defaultValue = "none")
            String requestId) {
        log.info("backend_request requestId={} pod={}", requestId, pod);
        return new BackendReply(pod, "v1", requestId);
    }

    public record BackendReply(String pod, String version, String requestId) {
    }
}
~~~

### 3.3. Client Using DiscoveryClient and LoadBalancer

`ClientConfiguration.java`:

~~~java
package example.evidence;

import java.time.Duration;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
@Profile("client")
public class ClientConfiguration {

    @Bean
    @LoadBalanced
    RestClient.Builder loadBalancedRestClientBuilder() {
        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofSeconds(2));
        factory.setReadTimeout(Duration.ofSeconds(2));
        return RestClient.builder().requestFactory(factory);
    }
}
~~~

`ClientController.java`:

~~~java
package example.evidence;

import java.util.List;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.server.ResponseStatusException;

@RestController
@Profile("client")
public class ClientController {

    private static final Logger log =
            LoggerFactory.getLogger(ClientController.class);

    private final DiscoveryClient discovery;
    private final RestClient client;
    private final String pod;
    private final String revision;
    private final boolean credentialConfigured;

    public ClientController(
            DiscoveryClient discovery,
            @LoadBalanced RestClient.Builder builder,
            @Value("${POD_NAME:local}") String pod,
            @Value("${lab.revision}") String revision,
            @Value("${lab.credential}") String credential) {
        this.discovery = discovery;
        this.client = builder.build();
        this.pod = pod;
        this.revision = revision;
        this.credentialConfigured = !credential.isBlank();
    }

    @GetMapping("/api/config")
    public ConfigReply config() {
        return new ConfigReply(pod, revision, credentialConfigured);
    }

    @GetMapping("/api/instances")
    public List<InstanceReply> instances() {
        return discovery.getInstances("catalog-api").stream()
                .map(instance -> new InstanceReply(
                        instance.getHost(), instance.getPort()))
                .toList();
    }

    @GetMapping("/api/call")
    public CallReply call() {
        String requestId = UUID.randomUUID().toString();
        try {
            BackendReply backend = client.get()
                    .uri("http://catalog-api/api/id")
                    .header("X-Request-Id", requestId)
                    .retrieve()
                    .body(BackendReply.class);
            if (backend == null) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_GATEWAY, "empty backend response");
            }
            log.info("client_call requestId={} caller={} backend={} revision={}",
                    requestId, pod, backend.pod(), revision);
            return new CallReply(requestId, pod, revision, backend);
        }
        catch (RestClientException ex) {
            log.warn("client_call_failed requestId={} caller={} type={}",
                    requestId, pod, ex.getClass().getSimpleName());
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE, "backend unavailable");
        }
    }

    public record ConfigReply(
            String pod, String revision, boolean credentialConfigured) {
    }

    public record InstanceReply(String host, int port) {
    }

    public record BackendReply(
            String pod, String version, String requestId) {
    }

    public record CallReply(
            String requestId, String caller, String revision,
            BackendReply backend) {
    }
}
~~~

`@LoadBalanced RestClient.Builder` accepts a service ID in place of hardcoded Pod addresses. Refer to [Spring Cloud Commons 4.3](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/common-abstractions.html).

The Secret observation endpoint returns only a boolean; it does not prove Secret rotation or that the credential authenticates against an external system. This lesson's scope only verifies that the required value was loaded at startup.

### 3.4. Profile-Specific Configuration

`application.yaml`:

~~~yaml
spring:
  application:
    name: sck-evidence
  cloud:
    discovery:
      enabled: false
      client:
        health-indicator:
          enabled: false
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: false
      secrets:
        enabled: false
      reload:
        enabled: false

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
  health:
    kubernetes:
      enabled: false
~~~

`application-client.yaml`:

~~~yaml
spring:
  config:
    import: "kubernetes:"
  cloud:
    discovery:
      enabled: true
    loadbalancer:
      cache:
        enabled: false
      retry:
        enabled: false
    kubernetes:
      client:
        namespace: sck-evidence
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - sck-evidence
        service-labels:
          app: catalog-api
        use-endpoint-slices: true
        include-not-ready-addresses: false
        primary-port-name: http
      loadbalancer:
        mode: POD
      config:
        enabled: true
        namespace: sck-evidence
        name: demo-client-config
        include-profile-specific-sources: false
        fail-fast: true
      secrets:
        enabled: true
        enable-api: true
        namespace: sck-evidence
        name: demo-client-secret
        include-profile-specific-sources: false
        fail-fast: true
~~~

The 3.3 branch supports EndpointSlice selection with the corresponding properties and requires matching cluster/RBAC support. See [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html). Disabling the LoadBalancer cache does not eliminate all Kubernetes client caches or convergence latency.

Config Data is imported only in the client profile. The backend does not need to read configuration via the API. Do not add bootstrap alongside `spring.config.import`; see [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

## 4. Consolidating Source Manifests with Kustomize

Kustomize maintains a single set of source resources and renders deterministic deployment inputs. The rendered output is what gets hashed, validated, and applied during the test run. Refer to [Declarative Management of Kubernetes Objects Using Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

### 4.1. Namespace and Identities

`manifests/base/namespace.yaml`:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-evidence
~~~

`manifests/base/access.yaml`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: demo-client
  namespace: sck-evidence
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-api
  namespace: sck-evidence
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: demo-client-reader
  namespace: sck-evidence
rules:
  - apiGroups: [""]
    resources: ["services", "pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["configmaps", "secrets"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: demo-client-reader
  namespace: sck-evidence
subjects:
  - kind: ServiceAccount
    name: demo-client
    namespace: sck-evidence
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: demo-client-reader
~~~

The Role is bound only to the client. Because the backend does not need to call the Kubernetes API, it receives no RoleBinding and does not mount a token.

`list` permission on Secrets can read Secret payloads across the namespace; hence this namespace contains only dummy lab data. This sample is not a shared permission template for arbitrary environments.

### 4.2. Configuration Sources

`manifests/base/configuration.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-client-config
  namespace: sck-evidence
data:
  application.yaml: |-
    lab:
      revision: r1
---
apiVersion: v1
kind: Secret
metadata:
  name: demo-client-secret
  namespace: sck-evidence
type: Opaque
stringData:
  lab.credential: lab-only-placeholder
~~~

Dummy Secret values must never appear in responses or logs. Store only loaded status and source identity. In real systems, never treat a rendered manifest containing Secrets as a freely shareable artifact.

### 4.3. Workloads and Services

`manifests/base/workloads.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: sck-evidence
spec:
  replicas: 2
  revisionHistoryLimit: 3
  progressDeadlineSeconds: 180
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      serviceAccountName: catalog-api
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: sck-evidence:1
          imagePullPolicy: IfNotPresent
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: backend
            - name: SPRING_APPLICATION_NAME
              value: catalog-api
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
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
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: sck-evidence
  labels:
    app: catalog-api
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-client
  namespace: sck-evidence
spec:
  replicas: 1
  revisionHistoryLimit: 3
  progressDeadlineSeconds: 180
  selector:
    matchLabels:
      app: demo-client
  template:
    metadata:
      labels:
        app: demo-client
    spec:
      serviceAccountName: demo-client
      automountServiceAccountToken: true
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: sck-evidence:1
          imagePullPolicy: IfNotPresent
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: client
            - name: SPRING_APPLICATION_NAME
              value: demo-client
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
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
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: demo-client
  namespace: sck-evidence
  labels:
    app: demo-client
spec:
  selector:
    app: demo-client
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

The startup probe gives the application time to initialize before the remaining probes take over. Readiness controls traffic reception; liveness detects conditions requiring a restart. See [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

In this lab, client readiness does not directly depend on whether the backend currently has replicas. Therefore dedicated business checks are required; a Ready Pod does not guarantee every external dependency responds.

### 4.4. Kustomization

`manifests/base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - namespace.yaml
  - access.yaml
  - configuration.yaml
  - workloads.yaml
~~~

Before rendering, verify all links: Service selector matches Pod labels, port name matches targetPort, profile is correct, ConfigMap/Secret names match app configuration, and ServiceAccount matches RoleBinding.

The Kubernetes controller creates EndpointSlices for the Service's backends based on actual Pod state. Never hardcode Pod IPs into manifests to make a single call succeed.

## 5. Creating an Identified Test Run

PowerShell commands run from the lab project directory. The example uses a kind cluster named `sck-evidence`; if a cluster already exists, use the appropriate context.

~~~powershell
kind create cluster --name sck-evidence
~~~

Create it only if that cluster does not exist yet. Then initialize variables and the run output directory:

~~~powershell
$labContext = "kind-sck-evidence"
$labNamespace = "sck-evidence"
$runId = [DateTime]::UtcNow.ToString("yyyyMMddTHHmmssZ")
$runDir = Join-Path "evidence" $runId
New-Item -ItemType Directory -Path $runDir -Force | Out-Null

function Invoke-Kube {
    $commandOutput = & kubectl --context=$labContext @args
    if ($LASTEXITCODE -ne 0) {
        throw "kubectl failed; inspect the command and stderr before continuing"
    }
    $commandOutput
}
~~~

The wrapper checks native command exit codes. Do not treat the final command in a pipeline succeeding as proof that all preceding commands succeeded.

### 5.1. Building and Capturing the Version Matrix

~~~powershell
mvn package -DskipTests
if ($LASTEXITCODE -ne 0) { throw "Build failed" }

$dependencyOutput = mvn dependency:tree "-Dincludes=org.springframework.cloud:*,io.fabric8:*"
if ($LASTEXITCODE -ne 0) { throw "Dependency inventory failed" }
$dependencyOutput | Set-Content -LiteralPath (Join-Path $runDir "dependencies.txt") -Encoding UTF8

docker build -t sck-evidence:1 .
if ($LASTEXITCODE -ne 0) { throw "Image build failed" }

kind load docker-image sck-evidence:1 --name sck-evidence
if ($LASTEXITCODE -ne 0) { throw "Image load failed" }

$versions = Invoke-Kube version -o json | ConvertFrom-Json
[pscustomobject]@{
    runId = $runId
    capturedAtUtc = [DateTime]::UtcNow.ToString("o")
    context = $labContext
    namespace = $labNamespace
    kubectl = $versions.clientVersion.gitVersion
    apiServer = $versions.serverVersion.gitVersion
    declaredBoot = "3.5.3"
    declaredCloudBom = "2025.0.3"
    resolvedDependencies = "dependencies.txt"
} | ConvertTo-Json -Depth 6 |
    Set-Content -LiteralPath (Join-Path $runDir "versions.json") -Encoding UTF8
~~~

The build above skips unit tests; compile/package results must be recorded separately from the integration tests below. Resolved dependencies and the runtime image are the authoritative data for verifying actual versions.

If you rebuild the application, use a new tag and reload the matching image; never silently reuse an old tag and assume Pods run new code.

### 5.2. Rendering, Hashing, and Validating Against the API Server

Create the namespace first so server-side dry-run for namespaced resources has a valid target:

~~~powershell
Invoke-Kube apply -f manifests/base/namespace.yaml
$rendered = Invoke-Kube kustomize manifests/base
$renderedR1 = Join-Path $runDir "rendered-r1.yaml"
$rendered | Set-Content -LiteralPath $renderedR1 -Encoding UTF8

Get-FileHash -LiteralPath $renderedR1 -Algorithm SHA256 |
    Format-List |
    Out-String |
    Set-Content -LiteralPath (Join-Path $runDir "rendered-r1.sha256.txt") -Encoding UTF8

Invoke-Kube apply --dry-run=server -f $renderedR1
~~~

The namespace is applied separately because a dry-run Namespace does not persist the namespace in the cluster for subsequent requests. Document this initialization step clearly in the runbook.

Server-side dry-run validates schemas, validation hooks, and admission at the API layer. It does not start Pods or prove discovery/business logic; see [kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/).

Once validated, apply **the exact hashed file**:

~~~powershell
Invoke-Kube apply -f $renderedR1

$rolloutOutput = @(
    Invoke-Kube rollout status deployment/catalog-api -n $labNamespace --timeout=180s
    Invoke-Kube rollout status deployment/demo-client -n $labNamespace --timeout=180s
)
$rolloutOutput | Set-Content -LiteralPath (Join-Path $runDir "rollout.txt") -Encoding UTF8
~~~

If errors occur, preserve stdout/stderr and mark FAILED or BLOCKED according to root cause. Never discard failures and keep only a clean run.

### 5.3. Capturing Workload Identity and Runtime Images

~~~powershell
Invoke-Kube get pods -n $labNamespace -o wide |
    Set-Content -LiteralPath (Join-Path $runDir "pods.txt") -Encoding UTF8

$podList = Invoke-Kube get pods -n $labNamespace -o json | ConvertFrom-Json
$imageRows = @(
    foreach ($podItem in $podList.items) {
        foreach ($containerState in $podItem.status.containerStatuses) {
            [pscustomobject]@{
                pod = $podItem.metadata.name
                uid = $podItem.metadata.uid
                serviceAccount = $podItem.spec.serviceAccountName
                container = $containerState.name
                image = $containerState.image
                imageID = $containerState.imageID
                ready = $containerState.ready
                restarts = $containerState.restartCount
            }
        }
    }
)
ConvertTo-Json -InputObject $imageRows -Depth 6 |
    Set-Content -LiteralPath (Join-Path $runDir "images.json") -Encoding UTF8
~~~

Runtime `imageID` catches discrepancies that tags hide. A single snapshot reflects only the capture instant, so capture fresh snapshots after fault injections or major rollouts.

## 6. Test Matrix and Acceptance Criteria

Define criteria before running:

| ID | Test | Lab Pass Criterion |
| --- | --- | --- |
| M01 | Render and dry-run | Deterministic render, hashed, accepted by server |
| R01 | Identity/RBAC | Client reads required resources, no unneeded write permissions |
| H01 | Rollout/probes | Two backends and one client Ready, no abnormal restarts |
| C01 | Config loading | Revision r1 and `credentialConfigured=true` |
| D01 | Discovery | Application instances match Ready backend addresses |
| L01 | LoadBalancer path | Correlated request IDs, responses from both backends in sample run |
| F01 | Temporary backend loss | Errors observed; call path recovers after restoration |
| C02 | ConfigMap update | Distinguish before restart vs. r2 after rollout |
| B01 | Config rollback | After restore and restart, client reverts to r1 |
| E01 | Evidence | Artifacts, timestamps, and links supporting each conclusion |

A convergence target can be set at 60 seconds for the lab; this is a tester-chosen experimental threshold, not a timing guarantee from Spring or Kubernetes. Measure actual timings and note environment constraints if unmet.

## 7. Verifying RBAC and Baseline State

### 7.1. Allowed Permissions and Required Denials

Impersonation commands require corresponding operator privileges. If impersonation is unavailable, record BLOCKED for this check or test using the real identity; never conclude the application's ServiceAccount is misconfigured.

~~~powershell
$clientSubject = "system:serviceaccount:$($labNamespace):demo-client"

$allowed = @(
    Invoke-Kube auth can-i list services -n $labNamespace --as=$clientSubject
    Invoke-Kube auth can-i watch endpointslices.discovery.k8s.io -n $labNamespace --as=$clientSubject
    Invoke-Kube auth can-i list configmaps -n $labNamespace --as=$clientSubject
    Invoke-Kube auth can-i list secrets -n $labNamespace --as=$clientSubject
)
if (@($allowed | Where-Object { $_.Trim() -ne "yes" }).Count -gt 0) {
    throw "Required RBAC check did not return yes"
}

$deniedAnswer = & kubectl --context=$labContext auth can-i delete pods -n $labNamespace --as=$clientSubject
$deniedExit = $LASTEXITCODE

if ($deniedExit -ne 1 -or ($deniedAnswer -join "").Trim() -ne "no") {
    throw "Expected denial was not verified; inspect permissions and impersonation"
}

[pscustomobject]@{
    capturedAtUtc = [DateTime]::UtcNow.ToString("o")
    subject = $clientSubject
    requiredReads = "PASS"
    deletePodsDenied = "PASS"
} | ConvertTo-Json |
    Set-Content -LiteralPath (Join-Path $runDir "rbac.json") -Encoding UTF8
~~~

Do not pass commands expecting exit code 1 through a wrapper that treats every non-zero exit code as fatal. An expected `no` differs from a connectivity error or denied impersonation.

Also check that the client cannot write ConfigMaps if required by design, and that the backend cannot list Kubernetes resources. Authorization checks do not replace observing real requests from the JVM.

### 7.2. Selecting the Exact Client Pod

Re-read the Pod list after rollout:

~~~powershell
$clientPodList = Invoke-Kube get pods -n $labNamespace -l app=demo-client -o json |
    ConvertFrom-Json

$clientPod = ($clientPodList.items |
    Where-Object {
        $_.status.phase -eq "Running" -and
        $null -eq $_.metadata.deletionTimestamp
    } |
    Select-Object -First 1).metadata.name

if ([string]::IsNullOrWhiteSpace($clientPod)) {
    throw "No client Pod available"
}

$clientPod
~~~

In a separate terminal, target the exact Pod just identified:

~~~powershell
kubectl --context=kind-sck-evidence port-forward -n sck-evidence pod/CLIENT_POD_NAME 18080:8080
~~~

Replace `CLIENT_POD_NAME` with the actual Pod name. The test terminal continues using `http://127.0.0.1:18080`. Port-forwarding directly to the Pod ties responses to a specific replica.

### 7.3. Checking Health and Initial Configuration

~~~powershell
$liveness = Invoke-RestMethod "http://127.0.0.1:18080/actuator/health/liveness" -TimeoutSec 5
$readiness = Invoke-RestMethod "http://127.0.0.1:18080/actuator/health/readiness" -TimeoutSec 5
$configR1 = Invoke-RestMethod "http://127.0.0.1:18080/api/config" -TimeoutSec 5

if ($liveness.status -ne "UP" -or $readiness.status -ne "UP") {
    throw "Probe endpoint did not report UP"
}
if ($configR1.revision -ne "r1" -or $configR1.credentialConfigured -ne $true) {
    throw "Initial configuration contract failed"
}
if ($configR1.pod -ne $clientPod) {
    throw "Response came from a different Pod"
}

[pscustomobject]@{
    capturedAtUtc = [DateTime]::UtcNow.ToString("o")
    response = $configR1
} | ConvertTo-Json -Depth 6 |
    Set-Content -LiteralPath (Join-Path $runDir "config-r1.json") -Encoding UTF8
~~~

Returning only a boolean for the Secret must still be paired with the application requiring the property and configuring only the expected Secret source in the lab. Do not use this boolean to claim database logins or credential rotation were tested.

## 8. Cross-Checking Kubernetes EndpointSlices with DiscoveryClient

A Service can have multiple EndpointSlices. Read all slices belonging to the Service and verify addresses and ports rather than taking the first element as representative of all backends. See [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

The snippet below waits up to roughly 60 seconds for application state to match the Ready backends in the lab setup:

~~~powershell
$deadline = [DateTime]::UtcNow.AddSeconds(60)
$instanceMatch = $false

do {
    $sliceJson = Invoke-Kube get endpointslices.discovery.k8s.io -n $labNamespace -l kubernetes.io/service-name=catalog-api -o json --request-timeout=5s
    $sliceList = $sliceJson | ConvertFrom-Json

    $readyRows = @(
        foreach ($sliceItem in $sliceList.items) {
            $httpPort = ($sliceItem.ports |
                Where-Object { $_.name -eq "http" } |
                Select-Object -First 1).port

            foreach ($endpointItem in $sliceItem.endpoints) {
                if ($endpointItem.conditions.ready -eq $true) {
                    foreach ($endpointAddress in $endpointItem.addresses) {
                        [pscustomobject]@{
                            slice = $sliceItem.metadata.name
                            pod = $endpointItem.targetRef.name
                            address = $endpointAddress
                            port = $httpPort
                        }
                    }
                }
            }
        }
    )

    $instances = @(Invoke-RestMethod "http://127.0.0.1:18080/api/instances" -TimeoutSec 5)
    $expectedHosts = @($readyRows.address | Sort-Object -Unique)
    $actualHosts = @($instances.host | Sort-Object -Unique)
    $readyPodNames = @($readyRows.pod | Sort-Object -Unique)

    if ($expectedHosts.Count -gt 0 -and $actualHosts.Count -gt 0) {
        $hostDifference = @(Compare-Object -ReferenceObject $expectedHosts -DifferenceObject $actualHosts)
        $badPorts = @($instances | Where-Object { $_.port -ne 8080 })
        $instanceMatch = (
            $readyPodNames.Count -eq 2 -and
            $hostDifference.Count -eq 0 -and
            $badPorts.Count -eq 0
        )
    }

    if (-not $instanceMatch) {
        Start-Sleep -Seconds 1
    }
} while (-not $instanceMatch -and [DateTime]::UtcNow -lt $deadline)

$sliceJson | Set-Content -LiteralPath (Join-Path $runDir "endpointslices.json") -Encoding UTF8
ConvertTo-Json -InputObject $readyRows -Depth 6 |
    Set-Content -LiteralPath (Join-Path $runDir "ready-backends.json") -Encoding UTF8
ConvertTo-Json -InputObject $instances -Depth 6 |
    Set-Content -LiteralPath (Join-Path $runDir "instances.json") -Encoding UTF8

if (-not $instanceMatch) {
    throw "Discovery did not match the two ready backends within the lab target"
}
~~~

This check targets the Service/port model and lab topology in use. For dual-stack or other address filtering options, adapt the comparison contract rather than treating every address-count difference as an error.

API or HTTP errors fail the check; never flip to PASS upon timeout. If transport-error retries are added to the harness, record failure counts and reasons separately.

## 9. Proving the LoadBalancer Call Path

### 9.1. Function to Capture One Request Sample

~~~powershell
function Get-LabCallSample {
    $startedAtUtc = [DateTime]::UtcNow.ToString("o")
    $watch = [System.Diagnostics.Stopwatch]::StartNew()

    try {
        $reply = Invoke-RestMethod "http://127.0.0.1:18080/api/call" -TimeoutSec 8
        $watch.Stop()
        [pscustomobject]@{
            capturedAtUtc = $startedAtUtc
            httpStatus = 200
            elapsedMs = $watch.ElapsedMilliseconds
            requestId = $reply.requestId
            caller = $reply.caller
            backendPod = $reply.backend.pod
            revision = $reply.revision
            correlationValid = (
                -not [string]::IsNullOrWhiteSpace($reply.requestId) -and
                $reply.requestId -eq $reply.backend.requestId
            )
            failureKind = ""
        }
    }
    catch {
        $watch.Stop()
        $httpStatus = 0
        if ($null -ne $_.Exception.Response) {
            $httpStatus = [int]$_.Exception.Response.StatusCode
        }

        [pscustomobject]@{
            capturedAtUtc = $startedAtUtc
            httpStatus = $httpStatus
            elapsedMs = $watch.ElapsedMilliseconds
            requestId = ""
            caller = ""
            backendPod = ""
            revision = ""
            correlationValid = $false
            failureKind = if ($httpStatus -eq 0) { "transport" } else { "http" }
        }
    }
}
~~~

HTTP status `0` in the output file is a harness convention for transport failures, not an actual HTTP status code. For example, a dropped port-forward must be distinguished from the application returning 503.

### 9.2. Calling Repeatedly and Validating Payloads

~~~powershell
$callRows = @(
    for ($requestIndex = 0; $requestIndex -lt 30; $requestIndex++) {
        Get-LabCallSample
        Start-Sleep -Milliseconds 100
    }
)

$callRows | Export-Csv -LiteralPath (Join-Path $runDir "calls.csv") -NoTypeInformation -Encoding UTF8

$badCalls = @($callRows |
    Where-Object {
        $_.httpStatus -ne 200 -or
        $_.correlationValid -ne $true -or
        $_.revision -ne "r1" -or
        $_.caller -ne $clientPod
    })

$observedBackends = @($callRows |
    Where-Object { $_.httpStatus -eq 200 } |
    Select-Object -ExpandProperty backendPod -Unique)

$unexpectedBackends = @($observedBackends |
    Where-Object { $_ -notin $readyPodNames })

if ($badCalls.Count -gt 0 -or
    $observedBackends.Count -lt 2 -or
    $unexpectedBackends.Count -gt 0) {
    throw "LoadBalancer path did not satisfy the lab contract"
}
~~~

Results must prove requests actually reached backends via the service ID, with request IDs propagated end to end. Do not check only HTTP 200 from the client.

Observing both backends in the sample run is a criterion of this lab configuration. Do not use a small sample to conclude traffic distribution is always balanced or to compute general backend selection probabilities.

Using a `requestId` from the CSV, locate matching lines in both client and backend logs. Never print Secret payloads to establish operational correlation.

## 10. Fault and Recovery Testing

### 10.1. Total Backend Loss

In the control terminal, confirm the baseline is two replicas, then scale the backend to zero replicas—strictly inside the lab namespace:

~~~powershell
Invoke-Kube scale deployment/catalog-api -n $labNamespace --replicas=0
Invoke-Kube get pods -n $labNamespace -l app=catalog-api
~~~

Watch `/api/instances` converge to an empty list and call `/api/call` repeatedly:

~~~powershell
$faultRows = @(
    for ($requestIndex = 0; $requestIndex -lt 15; $requestIndex++) {
        Get-LabCallSample
        Start-Sleep -Seconds 1
    }
)
$faultRows | Export-Csv -LiteralPath (Join-Path $runDir "fault-results.csv") -NoTypeInformation -Encoding UTF8
~~~

Expectations once backends are gone and the client has converged:

- The business endpoint reports unavailability; the sample controller maps RestClient errors to 503.
- Any harness transport errors are recorded separately.
- The client does not continuously restart simply because the backend has zero replicas.
- Client readiness may remain UP per the chosen design; it does not substitute for business-call outcomes.

If 200 responses continue briefly, check when Pods actually terminated and inspect cache/connection state before concluding. If no business error is observed after backends are gone, the test has not proven backend loss.

### 10.2. Recovery and Timing Measurement

~~~powershell
$recoveryStartedAt = [DateTime]::UtcNow

Invoke-Kube scale deployment/catalog-api -n $labNamespace --replicas=2
Invoke-Kube rollout status deployment/catalog-api -n $labNamespace --timeout=180s

$recoveryDeadline = [DateTime]::UtcNow.AddSeconds(60)
$recoverySample = $null

do {
    $candidateSample = Get-LabCallSample
    if ($candidateSample.httpStatus -eq 200 -and
        $candidateSample.correlationValid -eq $true) {
        $recoverySample = $candidateSample
        break
    }
    Start-Sleep -Seconds 1
} while ([DateTime]::UtcNow -lt $recoveryDeadline)

if ($null -eq $recoverySample) {
    throw "Business call did not recover within the lab target"
}

[pscustomobject]@{
    capturedAtUtc = [DateTime]::UtcNow.ToString("o")
    recoveryStartedAtUtc = $recoveryStartedAt.ToString("o")
    elapsedSeconds = ([DateTime]::UtcNow - $recoveryStartedAt).TotalSeconds
    firstSuccessfulSample = $recoverySample
} | ConvertTo-Json -Depth 6 |
    Set-Content -LiteralPath (Join-Path $runDir "recovery.json") -Encoding UTF8
~~~

This measurement includes Pod creation/startup and discovery convergence, not LoadBalancer latency alone. Split the milestones if you want to optimize a specific segment.

After recovery, re-run comparison D01 and call batch L01, saving under distinct filenames such as `instances-after-recovery.json` and `calls-after-recovery.csv` so baseline evidence is preserved.

### 10.3. Variant: Deleting One Backend Pod

You can delete a specific backend Pod while another terminal samples requests. The Deployment creates a replacement Pod.

Record the deletion timestamp, old/new Pod UIDs, errors during the transition window, and when the instance set stabilizes. Do not promise zero errors solely from having two replicas; graceful termination, readiness, caches, and in-flight requests all affect outcomes.

If you run this variant, add its results separately. Never mark per-Pod failover tested when you only ran scale-to-zero.

## 11. Testing Configuration Updates and Rollback

### 11.1. New Revision Not Yet Loaded by the JVM

In `manifests/base/configuration.yaml`, change only `lab.revision` from `r1` to `r2`, keeping the dummy Secret unchanged. Render to a new file:

~~~powershell
$renderedR2 = Join-Path $runDir "rendered-r2.yaml"
Invoke-Kube kustomize manifests/base |
    Set-Content -LiteralPath $renderedR2 -Encoding UTF8

Get-FileHash -LiteralPath $renderedR2 -Algorithm SHA256 |
    Format-List |
    Out-String |
    Set-Content -LiteralPath (Join-Path $runDir "rendered-r2.sha256.txt") -Encoding UTF8

Invoke-Kube apply --dry-run=server -f $renderedR2
Invoke-Kube apply -f $renderedR2
~~~

Query `/api/config` on the current client Pod before restarting. With startup-only loading, seeing `r1` is expected. Save `config-before-restart.json` with timestamp and Pod name.

If `r2` appears immediately, do not overlook the discrepancy: check whether another refresh mechanism is enabled, the Pod was replaced, or actual configuration differs from the sample.

### 11.2. Rolling Out the Client to Pick Up Revision r2

~~~powershell
Invoke-Kube rollout restart deployment/demo-client -n $labNamespace
Invoke-Kube rollout status deployment/demo-client -n $labNamespace --timeout=180s
~~~

Re-select the client Pod, record the new UID, and reopen port-forward. Then run:

~~~powershell
$configR2 = Invoke-RestMethod "http://127.0.0.1:18080/api/config" -TimeoutSec 5
if ($configR2.revision -ne "r2" -or $configR2.credentialConfigured -ne $true) {
    throw "New Pod did not load revision r2"
}

[pscustomobject]@{
    capturedAtUtc = [DateTime]::UtcNow.ToString("o")
    response = $configR2
} | ConvertTo-Json -Depth 6 |
    Set-Content -LiteralPath (Join-Path $runDir "config-r2.json") -Encoding UTF8
~~~

Update the current Pod reference in the harness when re-running tests. New call batches must expect revision `r2`; do not keep the baseline `r1` assertion and misinterpret that failure as a LoadBalancer bug.

### 11.3. Restoring Revision r1

Restore source manifests back to r1 so they reflect the desired state. In a dedicated lab, you can re-apply the saved `rendered-r1` and restart the client:

~~~powershell
Invoke-Kube apply -f $renderedR1
Invoke-Kube rollout restart deployment/demo-client -n $labNamespace
Invoke-Kube rollout status deployment/demo-client -n $labNamespace --timeout=180s
~~~

Pick the new Pod, reopen port-forward, verify revision `r1`, and save `config-rollback.json`.

Re-applying the entire `rendered-r1` bundle also restores replicas and other resources inside it. Do not run that against a shared namespace without knowing which operational changes will be overwritten.

Deployment `rollout undo` does not automatically revert standalone ConfigMap/Secret contents. Therefore a rollback plan must record both images and configuration sources to restore. Refer to [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

### 11.4. If Choosing Hot Refresh via Configuration Watcher

That is an additional scope. You must add manifests, the watcher image/version, ServiceAccount/RBAC, watched sources/labels, an HTTP or Bus route, and refresh-capable beans.

Minimum evidence must connect: resource changed → watcher detected → notification sent → application received → value/behavior updated on every replica. Read [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Do not use the rollout test above to mark watcher PASS. When watcher is not deployed, record NOT_RUN or out-of-scope per the agreed boundaries.

## 12. Collecting Logs and Finalizing Records

### 12.1. Saving Logs After Test Runs

~~~powershell
Invoke-Kube logs -n $labNamespace -l app=demo-client --all-containers=true --prefix=true --timestamps=true --since=30m --max-log-requests=5 |
    Set-Content -LiteralPath (Join-Path $runDir "client.log") -Encoding UTF8

Invoke-Kube logs -n $labNamespace -l app=catalog-api --all-containers=true --prefix=true --timestamps=true --since=30m --max-log-requests=5 |
    Set-Content -LiteralPath (Join-Path $runDir "backend.log") -Encoding UTF8

Invoke-Kube get pods -n $labNamespace -o wide |
    Set-Content -LiteralPath (Join-Path $runDir "pods-final.txt") -Encoding UTF8

Invoke-Kube get events -n $labNamespace --sort-by=.metadata.creationTimestamp |
    Set-Content -LiteralPath (Join-Path $runDir "events.txt") -Encoding UTF8
~~~

Logs of deleted Pods may no longer be retrievable with the commands above. If you need continuous evidence across a disruption, capture logs beforehand, stream logs in a separate terminal, or use an existing centralized logging system. Never report "no errors" just because old Pod logs vanished.

Preserve timestamps and request IDs for correlation. Never enable full HTTP body logging or print Secrets merely to increase evidence volume.

### 12.2. results.csv Template

Each row represents a test actually executed:

~~~csv
testId,status,expected,observed,evidence
M01,PASS,server accepts rendered manifest,replace with actual result,rendered-r1.yaml
R01,PASS,required reads allowed and delete denied,replace with actual result,rbac.json
H01,PASS,2 backend and 1 client Ready,replace with actual result,pods.txt
C01,PASS,r1 and credential present,replace with actual result,config-r1.json
D01,PASS,discovery matches Ready backends,replace with actual result,instances.json
L01,PASS,correlated calls reach both backends,replace with actual result,calls.csv
F01,PASS,unavailable observed then recovery,replace with actual result,recovery.json
C02,PASS,new Pod reads r2,replace with actual result,config-r2.json
B01,PASS,configuration restored to r1,replace with actual result,config-rollback.json
W01,NOT_RUN,watcher outside baseline scope,not deployed,scope declaration
~~~

This is a structural template, not achieved results. When creating the real file, populate `observed` and `status` from real evidence; never copy PASS rows verbatim before running tests.

Use clear statuses:

| Status | Usage |
| --- | --- |
| PASS | Evidence exists satisfying the stated criterion |
| FAIL | Executed, result contradicted expectation |
| BLOCKED | Unable to verify due to environment/permission/input constraint |
| NOT_RUN | Not executed or out of scope; state reason |

Do not mark everything PASS simply because the build or rollout succeeded. A blocked test must not be turned into "not applicable" just to finish a report.

### 12.3. Contents of RUNBOOK.md

The runbook should enable a recipient to:

1. Identify the target cluster/context, namespace, versions, and images.
2. Build or fetch the right images, render manifests, and verify input hashes.
3. Initialize namespace, dry-run, apply, and wait for rollouts in order.
4. Execute each test and understand PASS/FAIL criteria.
5. Pinpoint errors across configuration, RBAC, discovery, HTTP, or probes.
6. Restore two backends, desired revision, and port-forward connections.
7. Roll back to a verified image/configuration set.
8. Clean up only lab resources when no longer needed.

Explicitly document any remaining dummy values, timing targets, unexecuted tests, and local environment limitations. Filenames or screenshots do not replace explaining what was observed.

## 13. Handover Package Acceptance Criteria

The handover package meets standards when someone else can trace the full chain:

~~~text
Source code and dependency set
        → image/runtime identity
        → source manifests and hashed rendered output
        → workload/Pod/ServiceAccount on cluster
        → tests with clear expectations
        → timestamped responses, logs, and snapshots
        → conclusions and recovery procedure
~~~

Verify that:

- Manifests do not depend on Pod IPs, hidden contexts, or values existing only on the author's machine.
- Client/backend permissions match actual needs; `cluster-admin` is never used to bypass errors.
- Discovery results and business call paths are proven separately.
- Ready state, restarts, and convergence during backend changes have supporting evidence.
- ConfigMaps/Secrets load from the intended sources at the chosen lifecycle point.
- Config updates, rollback, and watcher boundaries are scoped accurately.
- No real credentials appear in shared outputs.
- Every conclusion links to an evidence file; unmet items retain their true status.

Once finished, stop port-forward sessions. If the namespace is dedicated to the lab and holds no resources to preserve:

~~~powershell
kubectl --context=kind-sck-evidence delete namespace sck-evidence
~~~

This deletes resources in that namespace. Clean up only after saving required evidence and confirming no other workloads need to be kept. Deleting the cluster is unnecessary to complete the lesson.
