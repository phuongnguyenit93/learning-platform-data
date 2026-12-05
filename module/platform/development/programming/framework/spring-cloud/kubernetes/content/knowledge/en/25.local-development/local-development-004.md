# Running an Application Inside the Cluster with a ServiceAccount

## Objectives and Context

In the **Local Development** chapter of the `SPRING_CLOUD_KUBERNETES` module, running a Spring Boot application inside a local cluster lets you test the actual execution environment: which identity a Pod uses, where the client gets credentials, and which resources Kubernetes permits the application to read.

This lesson uses a `catalog-app` service with two replicas in the `sck-lab` namespace. The application uses Spring Cloud Kubernetes `DiscoveryClient` to read the list of Services and instances via the Kubernetes API. A ConfigMap supplies a message via an environment variable. Both mechanisms are placed side by side to make clear when a ServiceAccount requires API permissions.

After this lesson, you will be able to:

- Attach a dedicated ServiceAccount to Pods created by a Deployment.
- Distinguish token authentication, RBAC authorization, and network connectivity.
- Write a Role and RoleBinding scoped solely to discovery within a single namespace.
- Deploy a local image, observe readiness/liveness, and verify discovery results.
- Choose the appropriate approach for loading ConfigMaps, Secrets, and configuration updates instead of enabling every Spring Cloud Kubernetes feature.

The illustrative code uses Java 21 and Fabric8 configuration from the Spring Cloud Kubernetes 3.3.x line, alongside Spring Boot 3.5.x and Spring Cloud 2025.0.x. This is the version scope of the examples; when creating a new project for deployment, pick a still-supported version set per the [Spring Cloud release compatibility and support policy](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions). Do not manually override a Spring Cloud Kubernetes version that differs from the BOM-managed version.

## 1. Three Layers to Verify Separately

When an application calls the Kubernetes API, there are three independent questions:

| Layer | Question | Related components |
| --- | --- | --- |
| Connectivity and TLS | Can the Pod reach the API server and verify its certificate? | DNS, routing, NetworkPolicy, CA |
| Authentication | Which identity does the request represent? | ServiceAccount token |
| Authorization | What is that identity allowed to do, on which resources, and where? | Role, RoleBinding, and any other active RBAC permissions |

A ServiceAccount named `catalog-app` in the `sck-lab` namespace is represented by the identity:

```text
system:serviceaccount:sck-lab:catalog-app
```

A ServiceAccount does not automatically grant permission to read Services, ConfigMaps, or Secrets. Creating the account, attaching it to a Pod, and granting permissions are separate steps. Pods that do not specify an account use the namespace's `default` ServiceAccount; that does not mean they have administrative privileges. See the [Kubernetes ServiceAccount model](https://kubernetes.io/docs/concepts/security/service-accounts/).

```mermaid
sequenceDiagram
    participant App as App in Pod
    participant Client as Fabric8 client
    participant API as Kubernetes API server
    participant RBAC as RBAC authorizer
    App->>Client: DiscoveryClient.getServices()
    Client->>API: HTTPS, catalog-app token
    API->>API: Authenticate token
    API->>RBAC: Allowed to list services in sck-lab?
    RBAC-->>API: Allow or deny
    API-->>Client: Data or error code
    Client-->>App: Discovery result
```

A ServiceAccount also does not replace application user accounts. Callers of `catalog-app`'s REST API still need separate security controls when the application is exposed.

## 2. Where Do Credentials Inside a Pod Come From?

With the default mechanism in modern Kubernetes, a Pod receives a projected volume containing a time-bound token, CA certificate, and namespace. Kubelet manages token rotation; you do not need to create a static-token Secret to start this lab. These components are described in [bound ServiceAccount token volumes](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/).

Common paths inside the container are:

```text
/var/run/secrets/kubernetes.io/serviceaccount/token
/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
/var/run/secrets/kubernetes.io/serviceaccount/namespace
```

Clients supporting in-cluster configuration use this data together with the API server address provided by the cluster environment. Do not copy your development machine's `kubeconfig` into the image, hard-code bearer tokens, or disable TLS verification to work around certificate errors.

Tokens can rotate during a Pod's lifetime. Keep the credential management mechanism provided by the BOM-selected client version; avoid reading the token once at startup and caching it statically in an application configuration variable.

When a Pod genuinely needs to call the Kubernetes API, allow automatic token mounting. If a Pod only serves regular HTTP traffic and does not need this identity for anything else, consider `automountServiceAccountToken: false`. The value on the Pod spec takes precedence over the value on the ServiceAccount. This rule is stated in [configuring ServiceAccounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

## 3. Preparing the Lab

You need:

- Working Docker, JDK 21, and Maven or Maven Wrapper.
- `kubectl` and a local RBAC-enabled cluster; the examples below use kind with cluster name `sck-lab`.
- A deployment account permitted to create namespaces, ServiceAccounts, Roles, RoleBindings, ConfigMaps, Deployments, and Services in the lab environment.
- A Maven Spring Boot project with a compatible Spring Boot parent/plugin and Spring Cloud BOM within the version scope stated above.

The filenames below are simply the practice project structure that you create; the configuration snippets in this lesson do not create cluster resources on their own:

```text
pom.xml
Dockerfile
src/main/java/example/catalog/CatalogApplication.java
src/main/java/example/catalog/LabController.java
src/main/resources/application.yml
src/main/resources/application-k8s.yml
lab-access.yaml
lab-workload.yaml
```

If you do not have a kind cluster yet, create one and check the context in PowerShell:

```powershell
kind create cluster --name sck-lab
kubectl config current-context
kubectl cluster-info
```

With the newly created cluster, the context is typically `kind-sck-lab`. If the cluster already exists, just verify the context rather than recreating it. All deployment commands below must target the right lab cluster.

## 4. Spring Application Using DiscoveryClient

### 4.1. Dependencies

In a project whose versions are managed by the Spring Boot parent and Spring Cloud BOM, add these dependencies to `pom.xml`:

```xml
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
        <artifactId>spring-cloud-starter-kubernetes-fabric8</artifactId>
    </dependency>
</dependencies>
```

Set a fixed executable JAR name and use the Spring Boot plugin in the build section:

```xml
<build>
    <finalName>catalog-app</finalName>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

The Fabric8 starter above provides discovery directly via the Kubernetes API. `spring-cloud-starter-kubernetes-discoveryclient` is a different choice intended for an HTTP Discovery Server architecture; do not swap the two starters arbitrarily. This lesson does not add a ConfigMap/Secret starter because the sample configuration is injected into environment variables by Kubernetes. See [DiscoveryClient options](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

### 4.2. Java Code

`CatalogApplication.java`:

```java
package example.catalog;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;

@SpringBootApplication
@EnableDiscoveryClient
public class CatalogApplication {
    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}
```

`LabController.java`:

```java
package example.catalog;

import java.util.List;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/lab")
public class LabController {
    private final DiscoveryClient discovery;
    private final String podName;
    private final String namespace;
    private final String message;

    public LabController(
            DiscoveryClient discovery,
            @Value("${POD_NAME:unknown}") String podName,
            @Value("${POD_NAMESPACE:unknown}") String namespace,
            @Value("${lab.message:catalog-default}") String message) {
        this.discovery = discovery;
        this.podName = podName;
        this.namespace = namespace;
        this.message = message;
    }

    @GetMapping("/context")
    public Map<String, String> context() {
        return Map.of(
                "pod", podName,
                "namespace", namespace,
                "message", message);
    }

    @GetMapping("/services")
    public List<String> services() {
        return discovery.getServices();
    }

    @GetMapping("/instances/{serviceName}")
    public List<InstanceView> instances(@PathVariable String serviceName) {
        return discovery.getInstances(serviceName).stream()
                .map(instance -> new InstanceView(
                        instance.getServiceId(),
                        instance.getHost(),
                        instance.getPort()))
                .toList();
    }

    public record InstanceView(String serviceId, String host, int port) {
    }
}
```

The `/lab` endpoints exist strictly for lab observation and are accessed via `port-forward`. They do not return tokens, the full environment, or Secret data.

### 4.3. Base Configuration and In-Cluster Profile

`application.yml`:

```yaml
spring:
  application:
    name: catalog-app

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

`application-k8s.yml`:

```yaml
spring:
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
        primary-port-name: http
      config:
        enabled: false
      secrets:
        enabled: false
```

The `k8s` profile will be activated in the Deployment. The namespace comes from the Downward API rather than being hard-coded in the JAR. Discovery reads only the current namespace and uses EndpointSlices. Therefore, the Role must grant permissions for `endpointslices` in the `discovery.k8s.io` API group; permissions on `endpoints` in the core API do not substitute for it. See [discovery properties and EndpointSlice selection](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html).

Keep `include-not-ready-addresses: false` so normal discovery results exclude instances that are not ready. Do not enable this option just to make an empty instance list appear populated.

## 5. Creating the Identity and Discovery Permissions in the Namespace

Save the following as `lab-access.yaml` in your practice project:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-app
  namespace: sck-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-discovery
  namespace: sck-lab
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
  namespace: sck-lab
subjects:
  - kind: ServiceAccount
    name: catalog-app
    namespace: sck-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-discovery
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: sck-lab
data:
  LAB_MESSAGE: catalog-v1
```

How to read the manifest:

- `Role` restricts permissions to `sck-lab`; `RoleBinding` binds those permissions to the exact ServiceAccount.
- `apiGroups: [""]` denotes the core API. EndpointSlice belongs to a different API group, so it sits in a separate rule.
- `get` reads a single object, `list` retrieves a collection, and `watch` streams updates. A client using a cache/informer can require `list` and `watch` right at startup.
- This read-only permission set supports discovery and client Pod inspection. It does not grant permission to modify Deployments, delete Pods, or read Secrets.

This is a functional, namespace-scoped read permission set, not a claim that every client version uses every verb on every resource. You can narrow it further based on the exact version and configuration you are running. When switching to Endpoints mode, adjust the RBAC resources accordingly; do not add all resources at once to mask a misconfiguration.

RBAC is additive: a narrow Role does not revoke broader permissions granted by another binding. `resourceNames` is also not a general-purpose solution for a client that needs to list/watch multiple objects; restricting list/watch by name requires requests matching the name filter. These principles are explained in [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

The ConfigMap above does not appear in the Role because the application does not read it through the API. Kubelet injects the value into the container per the Pod spec in the next step. Nor do you need to grant `get secrets` to the application just so it can use the Pod's own projected token.

## 6. Packaging and Running Pods with the Right ServiceAccount

### 6.1. Building an Image for the Local Cluster

`Dockerfile`:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/catalog-app.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Package with Maven Wrapper on Windows, build the image, and load it into kind:

```powershell
.\mvnw.cmd clean package
if ($LASTEXITCODE -ne 0) { throw 'Maven build failed' }

docker build -t catalog-app:sa-lab-v1 .
if ($LASTEXITCODE -ne 0) { throw 'Docker build failed' }

kind load docker-image catalog-app:sa-lab-v1 --name sck-lab
if ($LASTEXITCODE -ne 0) { throw 'kind image load failed' }
```

If the project has no Wrapper, use `mvn clean package` with an installed Maven. Verify the build produces the executable JAR `target/catalog-app.jar` before building the image.

An image in your development machine's Docker daemon is not automatically present in the Kubernetes node's container runtime. `kind load` handles this for kind; minikube or registry-backed clusters require their respective workflows. Using a specific tag and `imagePullPolicy: IfNotPresent` ensures the node uses the loaded image. See [kind image loading guide](https://kind.sigs.k8s.io/docs/user/quick-start/#loading-an-image-into-your-cluster).

### 6.2. Deployment and Service

`lab-workload.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-app
  namespace: sck-lab
spec:
  replicas: 2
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
          image: catalog-app:sa-lab-v1
          imagePullPolicy: IfNotPresent
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: k8s
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: LAB_MESSAGE
              valueFrom:
                configMapKeyRef:
                  name: catalog-settings
                  key: LAB_MESSAGE
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=70.0"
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
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-app
  namespace: sck-lab
spec:
  selector:
    app: catalog-app
  ports:
    - name: http
      port: 8080
      targetPort: http
  type: ClusterIP
```

What determines the identity is `spec.template.spec.serviceAccountName`, not the Deployment's labels, image name, or `spring.application.name`. The ServiceAccount must exist in the Pod's namespace. When you need to change the ServiceAccount, update the Pod template and recreate Pods; do not treat editing the ServiceAccount object itself as changing the identity of an already-running Pod.

Labels in the Deployment selector, Pod template, and Service selector must match. `spring.application.name: catalog-app` does not automatically create a Kubernetes Service; the Service manifest does that.

### 6.3. Deploying in Order

```powershell
kubectl apply -f .\lab-access.yaml
if ($LASTEXITCODE -ne 0) { throw 'Access manifest apply failed' }

kubectl apply --dry-run=server -f .\lab-workload.yaml
if ($LASTEXITCODE -ne 0) { throw 'Workload validation failed' }

kubectl apply -f .\lab-workload.yaml
if ($LASTEXITCODE -ne 0) { throw 'Workload apply failed' }

kubectl -n sck-lab rollout status deployment/catalog-app --timeout=300s
kubectl -n sck-lab get pods -l app=catalog-app
```

The Namespace, ServiceAccount, bindings, and ConfigMap are created before the workload. `--dry-run=server` catches schema/admission errors; it does not run the application, prove the image is available, or verify every runtime permission the application will need.

Expected result: the Deployment has two ready replicas. If the rollout times out, inspect events and logs before increasing the timeout.

## 7. Verifying Actual Permissions and Behavior

### 7.1. Checking the Account Attached to the Pod

```powershell
kubectl -n sck-lab get pods -l app=catalog-app -o custom-columns='NAME:.metadata.name,SA:.spec.serviceAccountName,PHASE:.status.phase'

$catalogPod = kubectl -n sck-lab get pods -l app=catalog-app -o jsonpath='{.items[0].metadata.name}'
kubectl -n sck-lab describe pod $catalogPod
```

The `SA` column must be `catalog-app`. In the Pod description, check the Service Account and credential volume/mount. You can verify file readability without printing the token:

```powershell
kubectl -n sck-lab exec $catalogPod -- sh -c 'test -r /var/run/secrets/kubernetes.io/serviceaccount/token && echo token-readable'
kubectl -n sck-lab exec $catalogPod -- cat /var/run/secrets/kubernetes.io/serviceaccount/namespace
```

These two commands should show that the token is readable and the namespace is `sck-lab`. They only verify the mount and file read permissions inside the container; they do not prove the API has accepted the token.

### 7.2. Checking Allowed and Denied Permissions

Run the following commands impersonating the ServiceAccount under test:

```powershell
kubectl auth can-i list services -n sck-lab --as=system:serviceaccount:sck-lab:catalog-app
kubectl auth can-i watch endpointslices.discovery.k8s.io -n sck-lab --as=system:serviceaccount:sck-lab:catalog-app
kubectl auth can-i list pods -n sck-lab --as=system:serviceaccount:sck-lab:catalog-app

kubectl auth can-i get secrets -n sck-lab --as=system:serviceaccount:sck-lab:catalog-app
kubectl auth can-i get configmaps -n sck-lab --as=system:serviceaccount:sck-lab:catalog-app
kubectl auth can-i delete pods -n sck-lab --as=system:serviceaccount:sck-lab:catalog-app
kubectl auth can-i list services -n default --as=system:serviceaccount:sck-lab:catalog-app
```

In a lab cluster with no extra bindings, the first three commands return `yes` and the last four return `no`. `no` is the expected outcome of these boundary checks, even though the command may exit with a non-zero status code.

The `--as` option requires the user running `kubectl` to have permission to impersonate that identity. If impersonation is denied, you cannot conclude the ServiceAccount lacks discovery permissions. Ask the lab administrator to run this check; do not grant impersonation or `cluster-admin` to the application to work around it. See [kubectl auth can-i usage](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

`kubectl get services` succeeding on your development machine only proves the permissions of the account in your `kubeconfig`. It does not prove the Pod's permissions. Conversely, `can-i` reports the authorization decision without testing the network path or the token mounted in the container.

### 7.3. Verifying the Application Actually Discovers Instances

Open a PowerShell window and keep this command running:

```powershell
kubectl -n sck-lab port-forward service/catalog-app 18080:8080
```

In another window:

```powershell
Invoke-RestMethod http://localhost:18080/actuator/health/readiness
Invoke-RestMethod http://localhost:18080/lab/context
Invoke-RestMethod http://localhost:18080/lab/services
Invoke-RestMethod http://localhost:18080/lab/instances/catalog-app
```

Expected:

| Request | Data to observe |
| --- | --- |
| `/actuator/health/readiness` | `status` is `UP` once the application is ready |
| `/lab/context` | Namespace `sck-lab`, a Pod name, and message `catalog-v1` |
| `/lab/services` | Includes Service `catalog-app` |
| `/lab/instances/catalog-app` | Once both Pods are Ready and cache updates, two instances with Pod IPs and port `8080` |

IP addresses are dynamic data; do not hard-code example IPs as fixed assertions. During a rollout or while the cache is syncing, the instance count may fluctuate. `port-forward` picks one Pod to forward traffic to and is not a load-balancing test across the two replicas.

Cross-check Kubernetes state:

```powershell
kubectl -n sck-lab get service catalog-app
kubectl -n sck-lab get pods -l app=catalog-app --show-labels
kubectl -n sck-lab get endpointslices -l kubernetes.io/service-name=catalog-app -o yaml
kubectl -n sck-lab logs $catalogPod --tail=150
```

EndpointSlices contain endpoint addresses, ports, and readiness state. An empty instance list should be cross-checked against selectors, readiness, and API permissions rather than immediately blaming the ServiceAccount. See the [EndpointSlice model](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

## 8. Understanding Pod Health Properly

`Running`, `Ready`, and successful discovery are three distinct signals:

- `Running` indicates the Pod has entered the running phase; the container may still be starting up or functionally broken.
- Readiness determines whether the Pod is ready to receive traffic through a Service.
- Liveness detects unrecoverable application states that require a container restart.
- Startup probes give the application time to boot before the remaining probes take effect.

The example uses Actuator's liveness/readiness health groups. Do not use `/lab/services` as a liveness probe: a transient control-plane hiccup should not automatically trigger mass restart loops. When business logic requires discovery to work before serving requests, design an appropriate readiness check and understand the impact if the API server is disrupted. See [Actuator health and Kubernetes probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

The two default probes in this lesson are not sufficient proof of discovery permissions; you must still call `/lab/instances/catalog-app`. Conversely, discovery returning a list of Pods does not prove those Pods handle all business operations properly.

## 9. ConfigMaps, Secrets, and Application Permissions

### 9.1. Why Does the App Receive Config Without ConfigMap Read Permissions?

In the Deployment, `configMapKeyRef` tells Kubernetes to inject `LAB_MESSAGE` into the container's environment. The Java code itself sends no request to read ConfigMaps. Therefore, `can-i get configmaps = no` is completely consistent with `/lab/context` returning `catalog-v1`.

If you switch to Spring Cloud Kubernetes reading configuration via the API, the path changes: you need the matching config starter, an import setting such as `spring.config.import: "kubernetes:"`, the source namespace/name, and appropriate API permissions. Do not copy legacy bootstrap configuration while also enabling Config Data import. See [Kubernetes PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

| How data is provided | Does the app call the API itself to read data? | RBAC implication for the app |
| --- | --- | --- |
| ConfigMap/Secret via Pod `env` or volume | No, if only consuming data already injected by Kubernetes | Do not grant API read permissions just because you use this method |
| Spring Cloud Kubernetes reading ConfigMap via API | Yes | Grant permissions matching actual lookup and watch behavior |
| Reading Secrets via Kubernetes API | Yes | Requires Secret permissions; scope and verbs must be tightly restricted |
| Standalone Configuration Watcher | Watcher calls the API to watch config | Use a separate identity/permissions for the Watcher apart from the app |

Do not add `secrets: [get, list, watch]` to every discovery Role. `list` on Secrets can return sensitive payloads for multiple Secrets. Base64 in the `data` field is not encryption protecting secrets. Secrets holding service passwords and ServiceAccount tokens used to call the API serve different purposes; see the [Kubernetes Secrets documentation](https://kubernetes.io/docs/concepts/configuration/secret/).

### 9.2. Changing a ConfigMap Does Not Change a Running Process's Environment Variables

Try updating the ConfigMap using the deployment account:

```powershell
kubectl -n sck-lab create configmap catalog-settings --from-literal=LAB_MESSAGE=catalog-v2 --dry-run=client -o yaml | kubectl apply -f -
```

Call `/lab/context` on an existing Pod: the message is still `catalog-v1`. Environment variables are fixed when the container is created; updating the ConfigMap does not modify the environment of a live process. See [using and updating ConfigMaps in Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/).

Create new Pods to pick up the new value:

```powershell
kubectl -n sck-lab rollout restart deployment/catalog-app
kubectl -n sck-lab rollout status deployment/catalog-app --timeout=300s
```

After the rollout, the old `port-forward` command may stop because the target Pod was replaced. Restart `port-forward` and call `/lab/context`; the expected result is `catalog-v2`.

If using ConfigMap volumes, Kubernetes updating the mounted files and Spring reloading values are two separate steps; `subPath` mounts also have specific update limitations. Configuration Watcher or `/actuator/refresh` cannot alter a process's environment variables. For live refresh, you must design configuration sources and binding/reload mechanisms that support it. This lab uses a rollout and neither enables Watcher nor exposes the refresh endpoint.

## 10. Troubleshooting by Symptom

| Symptom | Check first | Remediation |
| --- | --- | --- |
| `ImagePullBackOff` or `ErrImagePull` | Image tag, whether the node has the image, pull policy | Load the image into the right cluster or check the registry; unrelated to the discovery Role |
| `CreateContainerConfigError` | Does the ConfigMap/key exist in the right namespace? | Check Events, fix the `catalog-settings`/`LAB_MESSAGE` reference |
| Pod not created, reports ServiceAccount does not exist | ServiceAccount name and namespace | Apply the access manifest first; check `serviceAccountName` in the Pod template |
| HTTP `401 Unauthorized` from API | Missing token, wrong audience, expired, or overridden by config | Check volume mount and client credential resolution; remove hard-coded tokens/`kubeconfig` |
| HTTP `403 Forbidden` from API | Identity, verb, resource, API group, and namespace in the error | Fix the Role/RoleBinding for the exact operation needed; do not grant cluster-wide admin |
| Timeout, DNS, or TLS errors | API server connectivity, NetworkPolicy, CA, proxy | Fix network path/certificates; adding RBAC permissions will not fix connectivity errors |
| Discovery cache fails to initialize or app exits on startup | List/watch logs, namespace scope, EndpointSlice permissions | Fix the failing request; increasing startup probe thresholds will not fix an exiting app |
| Service exists, but instances are empty | Selector, Pod Ready state, EndpointSlice, discovery mode | Fix selector/probe or queried resource config; wait for cache sync |
| Pod Running, but not Ready | Application logs and readiness probe HTTP status | Check Actuator config, probe path/port, and startup duration |
| `can-i` returns `yes`, but Pod still fails | Are you checking the right account, and is the Pod using that token? | Inspect the actual Pod, client config, namespace, and network; `can-i` does not check the entire path |
| `can-i` returns `yes` for an action that should be forbidden | Is another binding granting extra permissions? | Audit cumulative permissions on that identity in the lab environment |

Observation commands are usually enough to pinpoint the failing step:

```powershell
kubectl -n sck-lab get pods -l app=catalog-app
kubectl -n sck-lab describe deployment catalog-app
kubectl -n sck-lab get events --sort-by=.lastTimestamp
kubectl -n sck-lab get role catalog-discovery -o yaml
kubectl -n sck-lab get rolebinding catalog-discovery -o yaml
```

If a container has restarted, pick a Pod name and inspect logs from the previous run:

```powershell
$catalogPod = kubectl -n sck-lab get pods -l app=catalog-app -o jsonpath='{.items[0].metadata.name}'
kubectl -n sck-lab logs $catalogPod --previous --tail=150
```

`--previous` only has data if the container in that Pod had a prior run. In `Forbidden` errors, record the exact resource, verb, API group, namespace, and identity; those are inputs for fixing permissions, not a reason to add wildcards.

## 11. Choosing Only the Features Actually Needed for Deployment

A ServiceAccount serves operations that require a Kubernetes API identity. Running an application inside Kubernetes does not automatically mean you need every Spring Cloud Kubernetes starter.

| Requirement | Appropriate choice | What to evaluate |
| --- | --- | --- |
| Only call a service via a stable DNS name | Kubernetes Service/DNS | Usually does not require the app to list Pods via the API |
| Need a `ServiceInstance` list in the Spring programming model | Spring Cloud Kubernetes `DiscoveryClient` | Identity, RBAC, namespace, and discovery cache |
| Need client-side instance selection algorithms | Spring Cloud LoadBalancer with an appropriate instance source | Discovery only supplies the list; it does not execute HTTP requests itself |
| Only load configuration at container creation | ConfigMap/Secret via env or volume | Update mechanism and process lifecycle |
| Need to read configuration via the Kubernetes API | Config starter and explicitly configured sources | Read permissions, missing-config handling, and update policy |
| Need centralized configuration change detection | Standalone Configuration Watcher | Watcher permissions, path to call apps, and securing management endpoints |

This lesson chooses `DiscoveryClient` to practice API permissions, ConfigMap via env to illustrate data injection, and rollout to update configuration. You do not need to add LoadBalancer or Configuration Watcher to achieve these goals.

For an application that only uses DNS and injected data, you can remove discovery, remove endpoints depending on `DiscoveryClient`, remove the unneeded Role/RoleBinding, and disable automatic token mounting if no other identity use case exists. For an application needing multi-namespace discovery, expand configuration and bindings intentionally; enabling `all-namespaces` does not automatically grant cluster-wide access permissions.

## 12. Self-Check Exercise

1. Prove that both Pods use the `catalog-app` ServiceAccount rather than just looking at the source YAML.
2. Record one `can-i` check that succeeds and one that is denied; explain why both results matter.
3. Cross-check `/lab/instances/catalog-app` against the EndpointSlice after both replicas are Ready.
4. Explain why the application receives `LAB_MESSAGE` even without `get configmaps` permission.
5. Update the message to `catalog-v2`, observe the old Pod, then roll out and inspect the new Pod.
6. List which components can be removed if the application only needs to call services via DNS.

Passing criteria include: the image runs in the lab cluster, the live Pods carry the right identity, discovery works in `sck-lab`, out-of-scope operations are denied, and configuration updates are explained accurately for the data source in use.

When finished practicing, stop the `port-forward` window with `Ctrl+C`. If the `sck-lab` namespace contains only resources for this lesson, you can clean up all lab resources:

```powershell
kubectl delete namespace sck-lab
```

This command deletes the namespace and the resources inside it. It does not delete the kind cluster or images in Docker on your development machine.
