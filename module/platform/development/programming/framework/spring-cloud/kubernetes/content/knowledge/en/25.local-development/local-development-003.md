# Running an Application Outside the Cluster with a Dedicated kubeconfig

## Purpose and Use Case

In the **Local Development** chapter of the **SPRING_CLOUD_KUBERNETES** module, we need to run the JVM from an IDE to set breakpoints while test Services and configuration remain on Kubernetes. Instead of packaging and redeploying after every edit, the local application uses a dedicated `kubeconfig` to call the Kubernetes API.

After this lesson, you will be able to:

- Target the right cluster, identity, and namespace without relying on the machine's default `kubeconfig`.
- Enable Kubernetes integration for an application running outside the cluster and inspect results with `DiscoveryClient`.
- Distinguish authentication, RBAC, TLS, discovery, and business-service connectivity errors.
- Extend to reading ConfigMaps and understand the prerequisites for using Secrets, LoadBalancer, and Configuration Watcher.
- Explain why a local JVM does not have its own Pod and why health results do not replace connectivity checks.

The Spring examples use the Config Data mechanism and Spring Cloud Kubernetes 3.3.x properties with Fabric8. Use a Spring Boot and Spring Cloud BOM compatible with your project; do not pick arbitrary starter version numbers to mix into a different release train. The [Spring Cloud release train compatibility matrix](https://spring.io/projects/spring-cloud/) is the reference when setting up your project.

## 1. Understanding Two Different Connection Paths

An out-of-cluster application has two independent networking needs:

| Connection path | Purpose | Prerequisites |
| --- | --- | --- |
| JVM → Kubernetes API | Read permitted Services, EndpointSlices, ConfigMaps, or Secrets | Reachable API address, valid CA certificate, valid credentials, and appropriate RBAC |
| JVM → business service | Make HTTP calls to applications like `catalog` | An address and network path reachable from the development machine |

```mermaid
flowchart LR
    IDE["IDE / JVM on dev machine"]
    KCFG["Dedicated kubeconfig"]
    API["Kubernetes API"]
    META["Service / EndpointSlice / ConfigMap"]
    FORWARD["127.0.0.1:18080"]
    POD["catalog Pod"]

    KCFG --> IDE
    IDE -->|"HTTPS, auth, and RBAC"| API
    API --> META
    IDE -->|"Test HTTP"| FORWARD
    FORWARD -->|"kubectl port-forward via API"| POD
```

A valid `kubeconfig` tells the client how to reach the API. It does not install cluster DNS on your laptop, create routes to Pod IPs, or turn the local machine into a Kubernetes Node. For example, being able to read the `catalog` Service does not mean your machine can call `catalog.dev-playground.svc.cluster.local` or an address like `10.244.1.23:8080` returned by discovery. Access scopes of different Service types are explained in the [Kubernetes Service documentation](https://kubernetes.io/docs/concepts/services-networking/service/).

In this lesson, the first step only proves **reading discovery data via the API**. Calling the service is tested separately via `port-forward`.

## 2. Preparing an Explicitly Scoped Environment

Use the illustrative values below and substitute them according to your assigned environment:

| Item | Value used in this lesson |
| --- | --- |
| Test namespace | `dev-playground` |
| Context in dedicated kubeconfig | `spring-cloud-dev` |
| Identity authenticated by the API | `developer-sck` |
| Spring application name | `local-k8s-demo` |
| Existing Service to observe | `catalog` |
| `catalog` Service port | `80`, forwarding to the Pod's HTTP port |
| Kubeconfig on development machine | `$env:USERPROFILE\.kube\spring-cloud-dev.yaml` |

You need a JDK compatible with the project, Maven or Maven Wrapper, `kubectl`, permission to use the test namespace, and network access to the API (such as via VPN). The namespace and `catalog` Service must be prepared by an administrator; the Service needs at least one Ready Pod so the instance inspection step returns data.

A discovery-reading identity does not need permissions to create namespaces, create Pods, or modify RBAC. The authorization manifests below are meant for someone with appropriate administrative privileges. Do not use admin credentials to run the application just to bypass `403` errors.

## 3. What Is Inside a Dedicated kubeconfig?

A `kubeconfig` organizes information into three sections:

- `clusters`: the API server address and CA data used to verify the server.
- `users`: client credential details or a mechanism to obtain them.
- `contexts`: pairs a cluster, a user entry, and a default namespace.

`current-context` determines which context is selected when the client has no other context-selection setting. See [organizing cluster access using kubeconfig](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/).

The following structural example is for reading comprehension only, **not usable credentials**:

```yaml
apiVersion: v1
kind: Config

clusters:
  - name: dev-cluster
    cluster:
      server: https://api.dev.example.internal:6443
      certificate-authority-data: <PROVIDED_BASE64_CA>

users:
  - name: dev-credentials
    user:
      client-certificate-data: <PROVIDED_BASE64_CLIENT_CERT>
      client-key-data: <PROVIDED_BASE64_CLIENT_KEY>

contexts:
  - name: spring-cloud-dev
    context:
      cluster: dev-cluster
      user: dev-credentials
      namespace: dev-playground

current-context: spring-cloud-dev
```

The name `dev-credentials` is an internal reference label in the file. It does not create a Kubernetes user with that name. With client-certificate authentication, the identity recognized by the API depends on the certificate's contents and the cluster's authentication configuration. In the RBAC example below, the administrator confirms the actual identity is `developer-sck`.

Another environment might use short-lived tokens or an `exec` credential plugin instead of certificates. If using `exec`, the plugin binary, `PATH`, and active login session must be available in the environment launching the JVM. Only accept `kubeconfig` files from trusted sources because they can specify executables to run.

Store `kubeconfig` files outside repositories, restrict file read permissions, and protect any referenced key files as well. Base64 encoding is not encryption. Do not include `client-key-data`, tokens, or credential-bearing config dumps in logs or support screenshots.

### Selecting the File Without Changing the Default kubeconfig

The hands-on commands below use PowerShell:

```powershell
$devKubeconfig = Join-Path $env:USERPROFILE '.kube\spring-cloud-dev.yaml'

if (-not (Test-Path -LiteralPath $devKubeconfig -PathType Leaf)) {
    throw 'Missing the dedicated kubeconfig provided by the development environment.'
}

kubectl --kubeconfig "$devKubeconfig" config get-contexts
kubectl --kubeconfig "$devKubeconfig" config current-context
```

Expect `current-context` to be `spring-cloud-dev`. If the dedicated file contains multiple contexts and you need to reselect:

```powershell
kubectl --kubeconfig "$devKubeconfig" config use-context spring-cloud-dev
kubectl --kubeconfig "$devKubeconfig" config set-context spring-cloud-dev --namespace dev-playground
```

These two commands update only the specified file. The simplest way to keep JVM runs reproducible is a dedicated file containing only the needed context with `current-context` already set.

You can verify the target endpoint without printing credentials:

```powershell
kubectl --kubeconfig "$devKubeconfig" config view --minify -o 'jsonpath={.clusters[0].cluster.server}'
kubectl --kubeconfig "$devKubeconfig" config view --minify -o 'jsonpath={.contexts[0].context.namespace}'
```

Do not use `--raw` to paste a full config dump into support tickets. If the CA or key path references external files, copying only the `kubeconfig` file to another machine or container may not be enough.

## 4. Granting RBAC Based on Features Actually Used

This lab chooses EndpointSlices as the endpoint source via `use-endpoint-slices=true`. Therefore, Service read permissions belong to the empty API group, while EndpointSlices belong to `discovery.k8s.io`. [Spring Cloud Kubernetes DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html) describes this option.

An administrator applies the following Role and RoleBinding in the test namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: local-discovery-reader
  namespace: dev-playground
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: developer-local-discovery
  namespace: dev-playground
subjects:
  - kind: User
    name: developer-sck
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: local-discovery-reader
  apiGroup: rbac.authorization.k8s.io
```

`list` is used to retrieve the initial resource set and populate the cache; `watch` tracks changes. Checking only `get` on a single Service is not enough to conclude discovery will start cleanly.

The RoleBinding must match the authenticated identity. If the `kubeconfig` uses ServiceAccount credentials, the subject must be `kind: ServiceAccount` with the right `name` and `namespace`; do not leave the example's `User` subject unchanged. The roles of Role and RoleBinding are covered in the [RBAC documentation](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

The demo configuration does not fetch Pod labels or annotations and disables the Pod Health Indicator. If you later enable features that read Pods, review the corresponding permissions. If you switch back to the `Endpoints` source, you must grant read access to `endpoints` in the empty API group; a Role scoped strictly to EndpointSlices does not replace that permission.

### Testing with the Exact Credentials That Will Run the App

```powershell
$devNamespace = 'dev-playground'

kubectl --kubeconfig "$devKubeconfig" auth can-i get services -n "$devNamespace"
kubectl --kubeconfig "$devKubeconfig" auth can-i list services -n "$devNamespace"
kubectl --kubeconfig "$devKubeconfig" auth can-i watch services -n "$devNamespace"

kubectl --kubeconfig "$devKubeconfig" auth can-i get endpointslices.discovery.k8s.io -n "$devNamespace"
kubectl --kubeconfig "$devKubeconfig" auth can-i list endpointslices.discovery.k8s.io -n "$devNamespace"
kubectl --kubeconfig "$devKubeconfig" auth can-i watch endpointslices.discovery.k8s.io -n "$devNamespace"

kubectl --kubeconfig "$devKubeconfig" get service catalog -n "$devNamespace"
kubectl --kubeconfig "$devKubeconfig" get endpointslices -n "$devNamespace" -l kubernetes.io/service-name=catalog
```

All permission checks should return `yes`; the final two commands should return the corresponding resource data. If supported by your environment, you can run `kubectl --kubeconfig "$devKubeconfig" auth whoami` to see the identity recognized by the API.

`auth can-i` checks the permissions of the active credentials; it does not prove there is a Ready endpoint or a network route to a Pod. Syntax for specifying resources and subresources is in the [kubectl auth can-i reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

## 5. Preparing the Spring Application with a Single Client Implementation

In a Spring Boot project whose versions are already managed by a compatible Spring Cloud BOM, add the following dependencies:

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

This is a dependency snippet, not a full `pom.xml`. The project needs a Spring Boot parent or equivalent dependency management, the Spring Cloud BOM, and the Spring Boot Maven plugin to build an executable JAR.

Use only one starter family: this lesson uses **Fabric8**. Do not also add `spring-cloud-starter-kubernetes-client` or `...-client-config`, as they belong to the separate Kubernetes Java Client implementation. The `fabric8` starter handles discovery; only add `fabric8-config` when you need ConfigMaps. The [starter list](https://docs.spring.io/spring-cloud-kubernetes/reference/getting-started.html) helps you choose the exact features needed instead of pulling in the `all` starter by default.

### Dedicated Profile for an Out-of-Cluster JVM

Create `application-local-k8s.yml` in the resources directory of your **practice application**:

```yaml
server:
  address: 127.0.0.1
  port: 8080

spring:
  application:
    name: local-k8s-demo
  main:
    cloud-platform: KUBERNETES
  cloud:
    kubernetes:
      client:
        namespace: ${DEV_K8S_NAMESPACE:dev-playground}
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - ${DEV_K8S_NAMESPACE:dev-playground}
        use-endpoint-slices: true
        include-not-ready-addresses: false
        metadata:
          add-pod-labels: false
          add-pod-annotations: false
      config:
        enabled: false
      secrets:
        enabled: false

management:
  endpoints:
    web:
      exposure:
        include: health
  health:
    kubernetes:
      enabled: false
```

This profile makes explicit decisions:

- `spring.main.cloud-platform=KUBERNETES` satisfies Kubernetes platform conditions when the JVM is not running inside a Pod.
- Both the client namespace and discovery scope are declared, avoiding reliance on the machine's default namespace.
- `all-namespaces=false` keeps reads scoped to the chosen environment.
- ConfigMaps and Secrets are excluded from the initial discovery run.
- HTTP listens only on loopback; diagnostic endpoints are not exposed to the broader network.

As of Spring Cloud Kubernetes 3.x, do not use the legacy `spring.cloud.kubernetes.enabled` property to enable platform detection. Setting `cloud-platform` only controls auto-configuration; it does not supply credentials or network connectivity. See [Kubernetes Ecosystem Awareness](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/kubernetes-awareness.html).

`local-k8s` is a Spring profile name we explicitly chose, distinct from the `spring-cloud-dev` context name. Switching the context in `kubeconfig` does not switch the Spring profile. Discovery and metadata properties can be cross-referenced in the [3.3 configuration appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html).

## 6. Writing an Endpoint to Observe Discovery

Place the following class in your practice application's package, for example `com.example.localk8s`:

```java
package com.example.localk8s;

import java.net.URI;
import java.util.List;
import java.util.Map;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@EnableDiscoveryClient
public class LocalKubernetesApplication {

    public static void main(String[] args) {
        SpringApplication.run(LocalKubernetesApplication.class, args);
    }

    @RestController
    @Profile("local-k8s")
    @RequestMapping("/local")
    static class LocalProbeController {

        private final DiscoveryClient discoveryClient;
        private final Environment environment;

        LocalProbeController(
                DiscoveryClient discoveryClient,
                Environment environment) {
            this.discoveryClient = discoveryClient;
            this.environment = environment;
        }

        @GetMapping("/services")
        List<String> services() {
            return discoveryClient.getServices();
        }

        @GetMapping("/instances/{serviceId}")
        Map<String, Object> instances(@PathVariable String serviceId) {
            List<InstanceView> result = discoveryClient
                    .getInstances(serviceId)
                    .stream()
                    .map(InstanceView::from)
                    .toList();

            return Map.of(
                    "serviceId", serviceId,
                    "count", result.size(),
                    "instances", result);
        }

        @GetMapping("/message")
        Map<String, String> message() {
            return Map.of(
                    "message",
                    environment.getProperty("demo.message", "local-default"));
        }
    }

    record InstanceView(String host, int port, URI uri) {

        static InstanceView from(ServiceInstance instance) {
            return new InstanceView(
                    instance.getHost(),
                    instance.getPort(),
                    instance.getUri());
        }
    }
}
```

The controller is only active when the `local-k8s` profile is enabled. The endpoints return instance addresses for inspection without calling those addresses or exposing full metadata or sensitive configuration. `/local/message` supports the ConfigMap section later.

Spring Cloud Kubernetes reads existing discovery resources from the API. It does not register the local JVM as a Pod or add your laptop's address to the `catalog` Service.

## 7. Passing the kubeconfig to the Right JVM Process

The `kubectl --kubeconfig ...` flag applies only to that `kubectl` invocation. The JVM knows nothing about that flag. With Fabric8, pass the path via the `KUBECONFIG` environment variable or the `kubeconfig` system property.

In the same PowerShell window where you will launch the application:

```powershell
$devKubeconfig = Join-Path $env:USERPROFILE '.kube\spring-cloud-dev.yaml'
$env:KUBECONFIG = $devKubeconfig
$env:DEV_K8S_NAMESPACE = 'dev-playground'

# Verify the exact file passed to the child process.
kubectl --kubeconfig "$env:KUBECONFIG" config current-context

# Run from the practice app directory containing the Maven Wrapper.
.\mvnw.cmd '-Dspring-boot.run.profiles=local-k8s' spring-boot:run
```

On Linux or macOS, the single-run equivalent is:

```bash
KUBECONFIG="$HOME/.kube/spring-cloud-dev.yaml" \
DEV_K8S_NAMESPACE=dev-playground \
./mvnw -Dspring-boot.run.profiles=local-k8s spring-boot:run
```

Or pass the system property directly when running an executable JAR, replacing the JAR path with your built artifact name:

```powershell
java "-Dkubeconfig=$devKubeconfig" -jar '.\target\local-k8s-demo.jar' --spring.profiles.active=local-k8s
```

The `-Dkubeconfig=...` argument goes before `-jar` so the JVM receives it as a system property. Do not replace it with `--kubeconfig=...` and expect Fabric8 to recognize it.

Fabric8 prioritizes system properties, followed by environment variables, then `kubeconfig` data and `ServiceAccount` configuration. Therefore, legacy settings like `-Dkubernetes.master=...`, `KUBERNETES_MASTER`, or credential overrides can prevent the app from using your intended connection. The precedence and property names are documented in [configuring the Fabric8 client](https://github.com/fabric8io/kubernetes-client#configuring-the-client).

To keep diagnostics straightforward, this lesson uses a single `KUBECONFIG` file rather than a concatenated list of files. Do not assume all `kubectl` merge rules match the exact Java client implementation and version you are running.

### When Running from an IDE

Configure the Run Configuration:

| Field | Value |
| --- | --- |
| Environment variable | `KUBECONFIG=<absolute path to dedicated file>` |
| Environment variable | `DEV_K8S_NAMESPACE=dev-playground` |
| Program arguments | `--spring.profiles.active=local-k8s` |
| VM options, if used instead of KUBECONFIG | `-Dkubeconfig=<absolute path>` |

In the environment variables field, enter the path using your IDE's syntax; do not include quotes as literal parts of the value. For VM options containing spaces, use the quoting syntax supported by your IDE.

An already-open IDE usually does not pick up environment variables just set in a different terminal. If `kubectl` works while the IDE fails, check the Run Configuration environment, `PATH` to any credential plugin, and the login session of the IDE process itself.

After editing a `kubeconfig`, context, or credentials, stop and restart the JVM. An already-initialized client will not necessarily reload all connection settings when you edit the file.

## 8. Layer-by-Layer Verification

Open another terminal:

```powershell
Invoke-RestMethod 'http://127.0.0.1:8080/actuator/health'
Invoke-RestMethod 'http://127.0.0.1:8080/local/services'
Invoke-RestMethod 'http://127.0.0.1:8080/local/instances/catalog' |
    ConvertTo-Json -Depth 6
```

Illustrative example output for the final request:

```json
{
  "serviceId": "catalog",
  "count": 1,
  "instances": [
    {
      "host": "10.244.1.23",
      "port": 8080,
      "uri": "http://10.244.1.23:8080"
    }
  ]
}
```

Actual addresses and instance counts depend on the cluster. The instance port may be the Pod endpoint port, which differs from port `80` exposed on the Service.

Cross-check the output with:

```powershell
kubectl --kubeconfig "$devKubeconfig" get service catalog -n dev-playground
kubectl --kubeconfig "$devKubeconfig" get endpointslices -n dev-playground -l kubernetes.io/service-name=catalog -o yaml
```

If no instances appear, inspect the Service selector, endpoint addresses, ports, and `conditions.ready`. The discovery cache takes time to reflect updates, so do not expect HTTP responses to change on the exact millisecond a cluster change occurs.

`/actuator/health` returning `UP` only reflects the enabled health contributors. In this profile, the Pod Health Indicator is disabled because the JVM does not represent an application Pod. Disabling uses `management.health.kubernetes.enabled=false` per the [Pod Health Indicator documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/pod-health-indicator.html). It does not disable `DiscoveryClient` and does not prove that the API or business services are always reachable.

If you need to monitor the health of the `catalog` Pod, use the Pod's status/probe data with appropriate Pod read permissions or the cluster's observability tools. A local JVM's `kubeconfig` does not create a local Pod for Kubernetes to monitor.

## 9. Calling Services via port-forward and Understanding LoadBalancer Limits

To test HTTP from your laptop without needing routes to the Pod network, open a terminal and keep this command running:

```powershell
kubectl --kubeconfig "$devKubeconfig" -n dev-playground port-forward --address 127.0.0.1 service/catalog 18080:80
```

From another terminal:

```powershell
# Replace "/" with the actual catalog path if needed.
Invoke-WebRequest 'http://127.0.0.1:18080/'
```

Port `80` on the right is the Service port; `kubectl` finds a matching Pod and forwards to its target port. When the selected Pod disappears, you must restart the forward session. This is not a load-distribution test across all replicas. See the [port-forward guide](https://kubernetes.io/docs/tasks/access-application-cluster/port-forward-access-application-cluster/).

The discovery Role above does not grant `port-forward` permissions. That feature requires permission to select/read Pods and access the `pods/portforward` subresource; an administrator grants this separately when needed. You can check beforehand:

```powershell
kubectl --kubeconfig "$devKubeconfig" auth can-i get pods -n dev-playground
kubectl --kubeconfig "$devKubeconfig" auth can-i list pods -n dev-playground
kubectl --kubeconfig "$devKubeconfig" auth can-i create pods --subresource=portforward -n dev-playground
```

Depending on the protocol and client version, the administrator may also need to check the actual request to the subresource, including `get` permission if that version uses the corresponding connection-upgrade path. Do not bundle `port-forward` permissions into every credential intended solely for reading configuration.

In the local application, if you want to call through the forwarded path, configure a standard HTTP client with base URL `http://127.0.0.1:18080`. Do not use a `@LoadBalanced` client for this loopback URL, because the host may be interpreted as a service ID.

With Spring Cloud LoadBalancer using `DiscoveryClient` results, selecting an instance does not create a route to that selected address. If the instance is a Pod IP unreachable from your laptop, the request still fails. Depending on your needs, you can use a local forwarded URL, a provisioned Ingress address, or a development network path with cluster access. Choose your networking approach before expanding the lesson to load balancing.

## 10. Intentional Extension: Reading a ConfigMap with the Same kubeconfig

Once discovery works, add the configuration starter from the same Fabric8 family:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

An administrator or someone with write permissions for test config prepares a ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: local-k8s-demo
  namespace: dev-playground
data:
  demo.message: "Configuration read from namespace dev-playground"
```

Add a configuration-reading Role and RoleBinding dedicated to this feature:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: local-config-reader
  namespace: dev-playground
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: developer-local-config
  namespace: dev-playground
subjects:
  - kind: User
    name: developer-sck
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: local-config-reader
  apiGroup: rbac.authorization.k8s.io
```

This extension only reads at startup, so `watch` is not granted for ConfigMaps. The `list` permission allows reading the set of ConfigMaps in the namespace; the practice namespace should be chosen to match the data scope the user is permitted to see.

In `application-local-k8s.yml`, replace the existing `spring.cloud.kubernetes.config` block with:

```yaml
spring:
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        name: local-k8s-demo
        namespace: ${DEV_K8S_NAMESPACE:dev-playground}
        include-profile-specific-sources: false
        fail-fast: true
```

This configuration must be **merged into the existing keys**; do not paste a second top-level `spring:` key into the same YAML document. Keep the `discovery`, `secrets`, and `cloud-platform` settings from the initial profile.

`spring.config.import` activates the Config Data mechanism. `fail-fast=true` tells startup to fail on configuration loading errors, helping catch connectivity/permission issues instead of silently continuing with default values. It does not replace validating required business configuration keys. This section does not use `optional:kubernetes:`, nor does it combine Config Data with `spring-cloud-starter-bootstrap`. The two mechanisms must be chosen separately per [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

Verify permissions and restart the application:

```powershell
kubectl --kubeconfig "$devKubeconfig" auth can-i get configmaps -n dev-playground
kubectl --kubeconfig "$devKubeconfig" auth can-i list configmaps -n dev-playground

Invoke-RestMethod 'http://127.0.0.1:8080/local/message'
```

Expect `message` to be the value from the ConfigMap rather than `local-default`. The name `local-k8s-demo` is specified explicitly so you do not have to guess which ConfigMap is loaded; see [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

To practice updates, someone with write permissions changes `demo.message` to a new string, then you stop and restart the JVM and call `/local/message`. Reloading is not enabled in this lesson's configuration; changing the ConfigMap does not automatically update a running process.

## 11. Secrets and Configuration Watcher: What Additional Conditions Are Needed?

### Secrets Do Not Automatically Follow ConfigMap Read Permissions

Keep `spring.cloud.kubernetes.secrets.enabled=false` if the lab does not use Secrets. If you need to read Secrets via the API in another lab, make explicit decisions for `secrets.enabled`, `secrets.enable-api`, names, namespace, and RBAC permissions. The `list secrets` permission exposes Secret values within the granted scope, so do not add it as a blanket fix for startup errors.

An out-of-cluster JVM does not have kubelet-mounted Secret volumes like a Pod does. Choose an appropriate development credential source and use only the test data needed; do not expose Secret contents via `/local/message`. Defaults for reading Secrets via the API and integration options are described in [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html).

### Watcher Needs Both a Notification Mechanism and a Path to the Application

Configuration Watcher can run in-cluster to watch for changes and trigger refreshes over HTTP or Spring Cloud Bus. However, a local JVM does not automatically appear among the Pods/Services that the watcher uses to locate applications. Furthermore, `127.0.0.1` seen from the watcher's Pod is that Pod's own loopback interface.

The `port-forward` earlier creates a **laptop → cluster** path. It does not create a **watcher → laptop** path. Testing refresh on a local JVM requires designing a dedicated notification channel or message bus, securing management endpoints, and using refresh-aware beans/configurations. This lesson restarts the JVM so observing changes remains repeatable without expanding infrastructure. The watcher mechanism is described in [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

## 12. Troubleshooting by Symptom

| Symptom | Check first | Remediation |
| --- | --- | --- |
| `kubectl` works, but the JVM cannot connect | `KUBECONFIG`, VM options, PATH/plugin, and Run Configuration environment | Pass the exact same file into the right JVM; remove old overrides from run configs |
| `UnknownHostException` for API hostname | Local machine DNS and VPN | Restore DNS/API reachability; verify the `server` field |
| `Connection refused` or timeout to API | Whether API listens at that address, VPN, firewall, proxy, and routes | Test from the exact machine/WSL/container running the JVM; do not raise timeouts to mask destination errors |
| `PKIX path building failed` or hostname mismatch | CA, certificate expiration, hostname in `kubeconfig` | Use the right CA/endpoint or reissued credentials; do not disable TLS verification |
| `401 Unauthorized` | Expired credentials, wrong issuer, or unauthenticated plugin | Refresh credentials via your environment's mechanism |
| `403 Forbidden` | Resource, API group, namespace, and verb in the error message | Run `auth can-i` with the exact same file; fix RoleBinding/Role scope |
| `list/watch endpointslices` error | Permissions in group `discovery.k8s.io`, endpoint source setting | Grant EndpointSlice permissions or intentionally switch the source and matching permissions |
| No Kubernetes `DiscoveryClient` | Starter, profile, `cloud-platform`, and properties disabling discovery | Check the `local-k8s` profile and auto-configuration conditions |
| Service exists, but zero instances | EndpointSlice, selector, Ready condition, port, and namespace | Fix Service/Pod data or query scope; do not include not-ready addresses to hide errors |
| Discovery returns IP, but HTTP times out | Route to Pod IP/ClusterIP | Use an appropriate access path like `port-forward` or a dev network |
| ConfigMap exists, but message stays default | Config starter, import, name, namespace, `list` permission, and property key | Check each value; restart after updating run configuration |
| Watcher reports change, but local JVM does not update | Event delivery path, refresh setup, and reachability to local JVM | Design an appropriate channel or restart as in the lab workflow |

If the JVM runs inside WSL or a container, `localhost`, `kubeconfig` paths, certificate files, and credential plugins are resolved inside that environment. A `kubeconfig` accessible from Windows is not guaranteed to work unmodified inside a Linux container; re-verify paths and endpoints from where the JVM actually runs.

When sharing error evidence, include only the context, namespace, resource type, verb, sanitized error message, and `auth can-i` output. Do not send the full `kubeconfig`, Secret values, or `Authorization` headers.

## 13. Hands-On Exercise and Completion Criteria

Follow these steps in order:

1. Obtain a dedicated `kubeconfig`, confirm context `spring-cloud-dev`, namespace `dev-playground`, and your assigned identity.
2. Using that file, check `get/list/watch` permissions for Services and EndpointSlices, then read the `catalog` Service.
3. Run Spring with the `local-k8s` profile, passing `KUBECONFIG` into the JVM process itself.
4. Call `/local/services` and `/local/instances/catalog`; compare the output with the API.
5. If granted `port-forward` permissions, call an endpoint on `catalog` via `127.0.0.1:18080`.
6. Complete the ConfigMap section, update the message using an identity with write permissions, restart the JVM, and confirm the new value.
7. Stop the JVM, stop the forward session with Ctrl+C; if you modified existing environment variables in your terminal, restore their previous values or close the practice terminal.

The lesson is complete when you can point to specific evidence for each conclusion:

| Conclusion | Evidence |
| --- | --- |
| Right target cluster | Context, API endpoint, and namespace of the dedicated file were verified |
| Right discovery permissions | RBAC checks return `yes` using the exact credentials the app uses |
| JVM reads discovery | Local endpoints return Services/instances matching API data |
| Machine can call business service | Request via the chosen access address returns the expected HTTP response |
| ConfigMap read succeeds (if extended) | `/local/message` returns the ConfigMap value after restart |
| Understand local environment limits | Can explain differences among API access, Service network paths, and refresh notifications |

Additional self-check questions:

- Why can `kubectl --kubeconfig ...` succeed while the JVM still reads a different `kubeconfig`?
- Why does `get service catalog` succeeding not prove the informer has sufficient permissions?
- Why can discovery return a Pod IP while Spring Cloud LoadBalancer still fails to call it?
- Why does enabling `cloud-platform=KUBERNETES` not create a Pod or register your laptop into a Service?
- Why does editing a ConfigMap not auto-refresh the local JVM in the current configuration?

If you can answer these questions, you understand how to use a dedicated `kubeconfig` for out-of-cluster Spring Cloud Kubernetes development and know when a plain configured URL suffices versus when discovery or config-watching mechanisms are actually needed.
