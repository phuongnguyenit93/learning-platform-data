# Comparing DNS Calls with DiscoveryClient and LoadBalancer

In the **Comprehensive Hands-On Project** chapter of the Spring Cloud Kubernetes (`SPRING_CLOUD_KUBERNETES`) module, you will call the same backend using three approaches, observe which Pod actually responds, and explain which component selects the destination.

The experiment uses a `catalog` Service with three replicas and a `caller` application in a dedicated `sck-call-paths` namespace. The Service exposes port 80, while the application inside the Pod listens on port 8080. This layout helps catch confusion between the Service port and the Pod port.

After this lesson, you should be able to:

- Distinguish DNS resolution, querying an instance list, and selecting an instance per request.
- Create a plain HTTP client and an HTTP client with Spring Cloud LoadBalancer without injecting the wrong bean.
- Cross-check ClusterIP, Pod IP, port, and Pod name from real evidence.
- Observe changes when scaling the backend or when no ready instances remain.
- Choose Spring Cloud Kubernetes features based on deployment requirements.

## 1. Three Call Paths to Verify

| Call Path | Caller Input | Who Selects the Backend? | Application Kubernetes API Read Permissions |
| --- | --- | --- | --- |
| ClusterIP Service DNS | `http://catalog.sck-call-paths.svc.cluster.local:80` | The cluster's Service networking mechanism selects the backend for the connection | The DNS path itself requires no discovery permissions |
| DiscoveryClient with manual selection | Service ID `catalog`, then picking one ServiceInstance | Application code selects an instance from the list | Discovery consumer requires appropriate permissions |
| Spring Cloud LoadBalancer | Logical URI `http://catalog` on a `@LoadBalanced` client | LoadBalancer selects a ServiceInstance from the discovery source | In this lesson it uses the same DiscoveryClient, so discovery permissions are required |

For a standard ClusterIP Service, the DNS record points to the ClusterIP and does not return a list of Pods for the application to choose from. Headless Services behave differently; this lesson uses a standard ClusterIP Service. [DNS for Services and Pods — Kubernetes](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)

DiscoveryClient supplies instance information; `getInstances("catalog")` itself neither sends business requests nor decides the request distribution algorithm.

```mermaid
flowchart LR
    C["caller"] --> D["Plain HTTP client: Service DNS, port 80"]
    D --> V["Service ClusterIP"]
    V --> P["catalog Pods, port 8080"]
    C --> M["DiscoveryClient + instance selection code"]
    M --> P
    C --> L["HTTP client with LoadBalancer"]
    L --> S["Instance list from DiscoveryClient"]
    S --> P
```

This lesson uses `spring-cloud-starter-loadbalancer` together with Kubernetes DiscoveryClient. The instance source is discovery, rather than using the dedicated Kubernetes LoadBalancer starter to switch to `SERVICE` mode. If you change the starter or supplier, you must re-verify the call path.

## 2. Preparing the Project and Lab Environment

Prerequisites:

- JDK 17 or higher matching the chosen version matrix, Maven, Docker, `kubectl`, and `kind`.
- A kind cluster named `sck-paths`, or create a dedicated cluster in the deployment step.
- Sufficient resources to run three backends and one caller; the Kubernetes API must support EndpointSlice `discovery.k8s.io/v1` compatible with the chosen client.
- Docker running Linux containers; the commands below use PowerShell.

The example pins Spring Boot 4.0.0 and Spring Cloud BOM 2025.1.0 to reproduce a GA milestone; this BOM manages Spring Cloud Kubernetes 5.0.0. When applying to a real system, check the latest patches and current support windows for the version matrix. [Spring Cloud BOM at tag 2025.1.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-release/v2025.1.0/spring-cloud-dependencies/pom.xml)

Create the learning project with this structure:

```text
sck-call-paths/
  pom.xml
  Dockerfile
  src/main/java/vn/example/sckpaths/CallPathsApplication.java
  src/main/resources/application.yml
  src/main/resources/application-caller.yml
  src/main/resources/application-backend.yml
  k8s/lab.yml
```

A single image will run two profiles: `backend` provides the Pod-identifying API; `caller` provides the API for comparing the three call paths.

## 3. Declaring Dependencies

Contents of `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.0.0</version>
        <relativePath/>
    </parent>

    <groupId>vn.example</groupId>
    <artifactId>sck-call-paths</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>17</java.version>
        <spring-cloud.version>2025.1.0</spring-cloud.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.cloud</groupId>
                <artifactId>spring-cloud-dependencies</artifactId>
                <version>${spring-cloud.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-kubernetes-client</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-loadbalancer</artifactId>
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
```

The Kubernetes Java Client starter provides discovery; the LoadBalancer starter provides the instance selection layer. Do not add the Fabric8 family alongside it. In this experiment, Config PropertySource, Secret PropertySource, and Configuration Watcher are not needed yet. [Starters — Spring Cloud Kubernetes 5.0](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/getting-started.html)

## 4. Writing an Application with Observable Call Paths

Contents of `CallPathsApplication.java`:

```java
package vn.example.sckpaths;

import java.net.InetAddress;
import java.net.URI;
import java.net.UnknownHostException;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.util.UriComponentsBuilder;

@SpringBootApplication
public class CallPathsApplication {
    private static final String SERVICE_ID = "catalog";
    private static final String SERVICE_DNS =
            "catalog.sck-call-paths.svc.cluster.local";

    public static void main(String[] args) {
        SpringApplication.run(CallPathsApplication.class, args);
    }

    private static JdkClientHttpRequestFactory requestFactory() {
        HttpClient httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .version(HttpClient.Version.HTTP_1_1)
                .build();
        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(httpClient);
        factory.setReadTimeout(Duration.ofSeconds(3));
        return factory;
    }

    public record BackendReply(String pod, String ip, String requestId) {
    }

    public record InstanceView(String host, int port, boolean secure) {
    }

    public record CallResult(
            String route, String requestedUri, BackendReply backend) {
    }

    @RestController
    @Profile("backend")
    public static class BackendController {
        private static final Logger LOG =
                LoggerFactory.getLogger(BackendController.class);
        private final String podName;
        private final String podIp;

        public BackendController(
                @Value("${POD_NAME:local}") String podName,
                @Value("${POD_IP:127.0.0.1}") String podIp) {
            this.podName = podName;
            this.podIp = podIp;
        }

        @GetMapping("/who")
        public BackendReply who(
                @RequestParam(name = "requestId", defaultValue = "external")
                String requestId) {
            LOG.info("requestId={} pod={} ip={}",
                    requestId, podName, podIp);
            return new BackendReply(podName, podIp, requestId);
        }
    }

    @Configuration(proxyBeanMethods = false)
    @Profile("caller")
    public static class CallerClients {
        @Bean("plainClient")
        public RestClient plainClient() {
            return RestClient.builder()
                    .requestFactory(requestFactory())
                    .build();
        }

        @Bean
        @LoadBalanced
        public RestClient.Builder balancedBuilder() {
            return RestClient.builder()
                    .requestFactory(requestFactory());
        }
    }

    @RestController
    @Profile("caller")
    public static class CallerController {
        private final RestClient plainClient;
        private final RestClient balancedClient;
        private final DiscoveryClient discoveryClient;

        public CallerController(
                @Qualifier("plainClient") RestClient plainClient,
                @LoadBalanced RestClient.Builder balancedBuilder,
                DiscoveryClient discoveryClient) {
            this.plainClient = plainClient;
            this.balancedClient = balancedBuilder.build();
            this.discoveryClient = discoveryClient;
        }

        @GetMapping("/compare/dns-records")
        public Map<String, Object> dnsRecords()
                throws UnknownHostException {
            List<String> addresses = Arrays.stream(
                            InetAddress.getAllByName(SERVICE_DNS))
                    .map(InetAddress::getHostAddress)
                    .toList();
            return Map.of("name", SERVICE_DNS, "addresses", addresses);
        }

        @GetMapping("/compare/instances")
        public List<InstanceView> instances() {
            return discoveryClient.getInstances(SERVICE_ID).stream()
                    .map(instance -> new InstanceView(
                            instance.getHost(),
                            instance.getPort(),
                            instance.isSecure()))
                    .toList();
        }

        @GetMapping("/compare/dns")
        public CallResult viaDns() {
            URI uri = whoUri(URI.create("http://" + SERVICE_DNS + ":80"));
            return call("dns", plainClient, uri);
        }

        @GetMapping("/compare/discovery")
        public CallResult viaDiscovery() {
            ServiceInstance selected =
                    discoveryClient.getInstances(SERVICE_ID).stream()
                            .sorted(Comparator
                                    .comparing(ServiceInstance::getHost)
                                    .thenComparingInt(ServiceInstance::getPort))
                            .findFirst()
                            .orElseThrow(() -> new ResponseStatusException(
                                    HttpStatus.SERVICE_UNAVAILABLE,
                                    "No catalog instance"));
            return call("discovery-first", plainClient,
                    whoUri(selected.getUri()));
        }

        @GetMapping("/compare/lb")
        public CallResult viaLoadBalancer() {
            return call("loadbalancer", balancedClient,
                    whoUri(URI.create("http://" + SERVICE_ID)));
        }

        private URI whoUri(URI baseUri) {
            return UriComponentsBuilder.fromUri(baseUri)
                    .path("/who")
                    .queryParam("requestId", UUID.randomUUID().toString())
                    .build()
                    .toUri();
        }

        private CallResult call(
                String route, RestClient client, URI uri) {
            try {
                BackendReply reply = client.get()
                        .uri(uri)
                        .retrieve()
                        .body(BackendReply.class);
                if (reply == null) {
                    throw new IllegalStateException("Empty backend reply");
                }
                return new CallResult(route, uri.toString(), reply);
            }
            catch (RestClientException | IllegalStateException ex) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_GATEWAY,
                        "Upstream call failed: "
                                + ex.getClass().getSimpleName(), ex);
            }
        }
    }
}
```

Intentional choices in the code:

- `plainClient` has no LoadBalancer attached and is used for both DNS and physical URIs retrieved from DiscoveryClient.
- Only `balancedBuilder` carries `@LoadBalanced`. LoadBalancer interprets the host `catalog` as a Service ID to resolve instances. [RestClient with LoadBalancer — Spring Cloud Commons](https://docs.spring.io/spring-cloud-commons/reference/5.0/spring-cloud-commons/common-abstractions.html)
- The `discovery-first` path sorts and picks the first element to make it clear that application code itself is choosing the target. This is not a recommended load-balancing policy.
- `requestedUri` records the URI before the interceptor runs. On the LoadBalancer path, this field still shows the logical host `catalog`; the Pod name and IP in `backend` reveal which instance answered.
- Each request includes an ID to correlate with backend logs. The HTTP client uses finite timeouts. [JdkClientHttpRequestFactory — Spring Framework](https://docs.spring.io/spring-framework/docs/7.0.x/javadoc-api/org/springframework/http/client/JdkClientHttpRequestFactory.html)

The example assumes the cluster domain is `cluster.local`. If your cluster uses a different domain, update `SERVICE_DNS` accordingly before building. The comparison endpoints are intended only for the lab or protected operational networks because they return internal addresses.

## 5. Common Configuration and Two Profiles

`application.yml`:

```yaml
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
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState
```

Two health groups serve `/livez` and `/readyz` on the application port. They do not aggregate the status of external services into liveness. [Kubernetes Probes — Spring Boot 4.0](https://docs.spring.io/spring-boot/4.0/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes)

`application-caller.yml`:

```yaml
spring:
  application:
    name: caller
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - sck-call-paths
        service-labels:
          lab: call-paths
        use-endpoint-slices: true
        include-not-ready-addresses: false
        primary-port-name: http
    loadbalancer:
      cache:
        enabled: false
      retry:
        enabled: false
```

Here the label filters **Service metadata**, not the Pod selector. Discovery reads EndpointSlices in the lab namespace and picks the port named `http`. Both the corresponding API and RBAC permissions are required. [DiscoveryClient — Spring Cloud Kubernetes 5.0](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/discovery-client.html)

The lab disables LoadBalancer's extra cache to make changes easier to observe and disables retries at this layer to classify results cleanly. Discovery caches/informers and control plane synchronization latency still exist; replica changes are not immediately reflected on every request. [LoadBalancer Caching — Spring Cloud Commons](https://docs.spring.io/spring-cloud-commons/reference/5.0/spring-cloud-commons/loadbalancer.html)

`application-backend.yml`:

```yaml
spring:
  application:
    name: catalog
  cloud:
    discovery:
      enabled: false
    kubernetes:
      discovery:
        enabled: false
```

The backend uses the same image but does not need to discover other services. The two controllers and HTTP client configurations are separated by profile, so the backend does not require a DiscoveryClient bean to handle `/who`.

## 6. Building the Image and Loading into kind

`Dockerfile`:

```dockerfile
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY target/sck-call-paths-1.0.0.jar app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

At the learning project root:

```powershell
java -version
mvn -version
mvn clean package
docker build -t sck-call-paths:1.0.0 .
```

Check existing kind clusters. If no lab cluster exists yet, create it:

```powershell
kind get clusters
kind create cluster --name sck-paths
```

If `sck-paths` already exists and is the lab cluster you want to use, skip the creation command. Then:

```powershell
kind load docker-image sck-call-paths:1.0.0 --name sck-paths

$context = 'kind-sck-paths'
$ns = 'sck-call-paths'
kubectl --context $context cluster-info
kubectl --context $context api-resources --api-group=discovery.k8s.io
```

Images on the Docker host are not automatically available inside kind nodes; `kind load` loads the image into the target cluster. The manifest below uses `IfNotPresent` to use the loaded image. [Loading an Image Into kind](https://kind.sigs.k8s.io/docs/user/quick-start/#loading-an-image-into-your-cluster)

For remote clusters, replace the load step by pushing to a registry and updating the image name in the manifest; nodes must have pull permissions for that registry.

## 7. Deploying Backend, Caller, and RBAC

Contents of `k8s/lab.yml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-call-paths
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: caller
  namespace: sck-call-paths
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: discovery-reader
  namespace: sck-call-paths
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
  name: caller-discovery-reader
  namespace: sck-call-paths
subjects:
  - kind: ServiceAccount
    name: caller
    namespace: sck-call-paths
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: discovery-reader
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: sck-call-paths
  labels:
    lab: call-paths
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: sck-call-paths
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: sck-call-paths:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: backend
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_IP
              valueFrom:
                fieldRef:
                  fieldPath: status.podIP
          resources:
            requests:
              cpu: 100m
              memory: 192Mi
            limits:
              cpu: "1"
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: caller
  namespace: sck-call-paths
spec:
  replicas: 1
  selector:
    matchLabels:
      app: caller
  template:
    metadata:
      labels:
        app: caller
    spec:
      serviceAccountName: caller
      containers:
        - name: app
          image: sck-call-paths:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: caller
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
```

The Downward API injects the Pod name and IP into the backend via environment variables; the application does not need to call the Kubernetes API to obtain those two values. [Expose Pod Information — Kubernetes](https://kubernetes.io/docs/tasks/inject-data-application/environment-variable-expose-pod-information/)

The Role is scoped to the lab namespace and grants no read permissions for ConfigMaps or Secrets. Discovery permissions belong to the `caller` ServiceAccount; the backend does not mount a token.

Deploy:

```powershell
kubectl --context $context apply -f k8s/lab.yml
kubectl --context $context -n $ns rollout status deployment/catalog --timeout=360s
kubectl --context $context -n $ns rollout status deployment/caller --timeout=360s
kubectl --context $context -n $ns get pods -o wide
kubectl --context $context -n $ns get service catalog
kubectl --context $context -n $ns get endpointslices -l kubernetes.io/service-name=catalog -o yaml
```

The output should show three Ready catalog Pods, one Ready caller Pod, a Service with a ClusterIP, and endpoints carrying target port 8080.

If caller fails to start due to 403, check using the exact identity:

```powershell
kubectl --context $context auth can-i list services -n $ns --as=system:serviceaccount:sck-call-paths:caller
kubectl --context $context auth can-i list endpointslices.discovery.k8s.io -n $ns --as=system:serviceaccount:sck-call-paths:caller
kubectl --context $context auth can-i watch endpointslices.discovery.k8s.io -n $ns --as=system:serviceaccount:sck-call-paths:caller
kubectl --context $context -n $ns logs deployment/caller --tail=100
```

`--as` checks require impersonation permissions for the user running the command. If that permission is denied, you cannot use the result to conclude the ServiceAccount lacks permissions.

## 8. Experiment 1: Comparing DNS and the Instance List

Open port-forward to caller in the first terminal:

```powershell
kubectl --context $context -n $ns port-forward deployment/caller 18080:8080
```

Second terminal:

```powershell
$baseUrl = 'http://127.0.0.1:18080'
Invoke-RestMethod "$baseUrl/compare/dns-records"
Invoke-RestMethod "$baseUrl/compare/instances"
```

Expected results:

- `dns-records` returns the ClusterIP address matching `kubectl get service catalog`.
- `instances` returns eligible Pod addresses along with port 8080.
- In a single-address-family lab with no ongoing rollout, there are typically three instances. Do not apply this count mechanically to dual-stack clusters or other discovery configurations.

The DNS lookup executes **inside caller**, even though you call the API via localhost. A laptop outside the cluster is not expected to resolve `.svc.cluster.local` names.

Continue calling the three paths:

```powershell
Invoke-RestMethod "$baseUrl/compare/dns" | ConvertTo-Json -Depth 5
Invoke-RestMethod "$baseUrl/compare/discovery" | ConvertTo-Json -Depth 5
Invoke-RestMethod "$baseUrl/compare/lb" | ConvertTo-Json -Depth 5
```

An illustrative response from the DNS path:

```json
{
  "route": "dns",
  "requestedUri": "http://catalog.sck-call-paths.svc.cluster.local:80/who?requestId=...",
  "backend": {
    "pod": "catalog-6d7c8f9b5d-abcde",
    "ip": "10.244.0.12",
    "requestId": "..."
  }
}
```

Record the requested URI, backend IP, and Pod name for each path. For the manual selection path, the physical URI must contain Pod port 8080. For LoadBalancer, the input URI remains the logical name; the physical target is substituted during request processing.

## 9. Experiment 2: Sending Multiple Requests and Interpreting Distribution

Collect 20 samples per path:

```powershell
$samples = foreach ($route in @('dns', 'discovery', 'lb')) {
    foreach ($attempt in 1..20) {
        try {
            $reply = Invoke-RestMethod "$baseUrl/compare/$route"
            [pscustomobject]@{
                Route = $route
                Attempt = $attempt
                Pod = $reply.backend.pod
                Ip = $reply.backend.ip
                RequestId = $reply.backend.requestId
                Error = ''
            }
        }
        catch {
            [pscustomobject]@{
                Route = $route
                Attempt = $attempt
                Pod = ''
                Ip = ''
                RequestId = ''
                Error = $_.Exception.Message
            }
        }
    }
}

$samples | Format-Table Route, Attempt, Pod, Ip, Error
$samples | Where-Object { $_.Error -eq '' } |
    Group-Object Route, Pod | Select-Object Name, Count
$samples | Where-Object { $_.Error -ne '' }
```

Interpret results by mechanism:

| Path | Observable Behavior | Appropriate Conclusion |
| --- | --- | --- |
| DNS | Many consecutive requests may hit the same Pod | HTTP connections are reused; do not infer that DNS balances per request |
| Manual Discovery | With a stable instance set, the first sorted instance repeats | The application code's algorithm determines distribution |
| LoadBalancer | Requests may alternate across instances | The LoadBalancer policy is selecting targets from discovery |

Spring Cloud LoadBalancer defaults to round-robin in this configuration. However, do not enforce a criterion that "20 requests must split strictly evenly": the instance set can change, request errors can occur, and concurrent requests alter observed ordering. [Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/5.0/spring-cloud-commons/loadbalancer.html)

Kubernetes Services do not guarantee per-HTTP-request round-robin. Results from a small sample are also insufficient to conclude which path is faster or more reliable.

Cross-check backend logs:

```powershell
kubectl --context $context -n $ns logs -l app=catalog --all-containers=true --prefix --tail=100
```

Search for the request ID from the response to see which Pod processed it. Backend responses and logs are better evidence than guessing the physical target from the logical host on a LoadBalancer URI.

## 10. Experiment 3: Scaling the Backend and Observing Update Latency

In the cluster management terminal:

```powershell
kubectl --context $context -n $ns scale deployment/catalog --replicas=5
kubectl --context $context -n $ns rollout status deployment/catalog --timeout=360s
kubectl --context $context -n $ns get pods -l app=catalog -o wide
kubectl --context $context -n $ns get endpointslices -l kubernetes.io/service-name=catalog
```

In the HTTP client terminal, check multiple times:

```powershell
Invoke-RestMethod "$baseUrl/compare/dns-records"
Invoke-RestMethod "$baseUrl/compare/instances"
Invoke-RestMethod "$baseUrl/compare/lb"
```

You should be able to explain:

1. The Service's ClusterIP stays the same unless the Service is recreated.
2. EndpointSlices add backends once the new Pods become eligible.
3. DiscoveryClient and LoadBalancer take time to see the change.
4. Existing Service connections do not necessarily switch immediately to new Pods.
5. The `discovery-first` path may select a different Pod if the first element after sorting changes.

Scale down to two replicas and repeat the observation:

```powershell
kubectl --context $context -n $ns scale deployment/catalog --replicas=2
kubectl --context $context -n $ns rollout status deployment/catalog --timeout=360s
```

Do not expect a removed backend to be reflected on the very next request. Record the scale timestamp, endpoint states, discovery results, and any call errors. Distinguish stale caches from active connections or terminating processes.

## 11. Experiment 4: No Backends Remaining

Keep the Service and caller intact, and scale catalog to 0:

```powershell
kubectl --context $context -n $ns scale deployment/catalog --replicas=0
kubectl --context $context -n $ns get pods -l app=catalog
kubectl --context $context -n $ns get endpointslices -l kubernetes.io/service-name=catalog -o yaml
```

Wait for Pods to terminate and data layers to update, then run:

```powershell
Invoke-RestMethod "$baseUrl/compare/dns-records"
Invoke-RestMethod "$baseUrl/compare/instances"
curl.exe -i --max-time 10 "$baseUrl/compare/dns"
curl.exe -i --max-time 10 "$baseUrl/compare/discovery"
curl.exe -i --max-time 10 "$baseUrl/compare/lb"
```

Distinguish the layers:

| Result | Meaning |
| --- | --- |
| DNS still returns ClusterIP | The Service still exists; does not prove serving backends exist |
| Discovery returns an empty list | No eligible instances remain in the updated source |
| Manual selection path returns 503 | Lab code explicitly returns an error when no instance exists |
| DNS or LB path fails | No serving target or call failed; inspect logs |

The lab's `call` helper translates `RestClientException` and `IllegalStateException` into HTTP 502. This is a convention of the demo API, not the default status code every LoadBalancer client must return. DNS lookup errors on the `dns-records` endpoint itself also have a separate handling flow.

Restore immediately after the test:

```powershell
kubectl --context $context -n $ns scale deployment/catalog --replicas=3
kubectl --context $context -n $ns rollout status deployment/catalog --timeout=360s
```

Call all three paths again to verify recovery; do not just check that replicas were created.

## 12. Mistakes That Skew Comparison Results

| Mistake | Why It Causes Confusion | How to Check |
| --- | --- | --- |
| Using a `@LoadBalanced` client for every URL | FQDNs may be interpreted as Service IDs | Inspect beans and qualifiers |
| Calling `http://catalog` with a plain client and treating it as LoadBalancer | Short names can be resolved by same-namespace DNS | Check interceptor configuration; do not infer from the URL string |
| Pairing a Pod IP with port 80 | That is the Service port; the lab backend uses 8080 | Compare Service targetPort, EndpointSlice, and ServiceInstance |
| Discovery is empty even though the Service exists | Wrong namespace, label, permissions, readiness, or primary port | Compare `instances`, RBAC, and endpoint data |
| DNS works but HTTP calls fail | Having a DNS record guarantees neither backends nor network reachability | Check Ready endpoints and call logs |
| Only one Pod receives DNS requests | Connection reuse can pin traffic to a single backend | Distinguish connection selection from per-HTTP-request selection |
| Caller fails to start after removing RBAC | Startup discovery/cache may fail before opening the HTTP server | Read startup logs; do not conclude DNS needs RBAC |
| Scale finishes but endpoints return stale data | Controller/watch/cache not yet synced or snapshots from different timestamps | Observe over time alongside UID/IP |

The caller sample combines three mechanisms in one process for easier comparison. Therefore, revoking caller's API permissions and seeing the entire application fail to start does not prove the DNS HTTP client needs discovery permissions. To measure that independence, run a process that only performs DNS calls without initializing discovery.

If you test the `spring-cloud-starter-kubernetes-client-loadbalancer` starter, check `spring.cloud.kubernetes.loadbalancer.mode`. `SERVICE` mode and `POD` mode have different target-selection paths; do not attribute results from that configuration to an experiment using the generic discovery supplier. [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html)

## 13. Choosing a Call Approach from Hands-On Results

| Requirement | Option to Consider |
| --- | --- |
| Stable calls to an in-cluster Service without needing instance metadata | DNS and ClusterIP Service are usually sufficient |
| Need to list instances or use instance metadata in application logic | DiscoveryClient |
| Need client-side instance selection policies and Spring HTTP client integration | Spring Cloud LoadBalancer with an appropriate instance source |
| A service mesh or infrastructure layer already handles routing | Evaluate existing routing paths and policies before adding a Pod selection layer |
| Need to update client configuration | Design ConfigMap/Secret and update mechanisms according to property semantics |

Configuration Watcher serves a different purpose: emitting notifications so applications receive configuration updates. It is not a prerequisite for calling Service DNS or performing instance selection in the lab. Adding dynamic configuration also does not automatically switch every HTTP client bean to new values; you must verify how clients are created and refreshed.

Do not use a single successful call as the sole criterion. Record at least:

- Which address DNS resolves to and which host/port discovery returns.
- The pre-interceptor URI, responding Pod, and request ID.
- Multi-request results when the instance set is stable.
- Behavior when scaling replicas up/down and when the endpoint list is empty.
- Required permissions and additional components for each call approach.

The lesson is complete when you can explain **where names are resolved, who selects the instance, which port is used, and how data changes are reflected**.

## 14. Cleaning Up the Lab Environment

Stop port-forward with Ctrl+C. If the `sck-call-paths` namespace only holds resources for this lesson, you can delete the entire lab namespace:

```powershell
kubectl --context $context get namespace sck-call-paths
kubectl --context $context delete namespace sck-call-paths
```

If the `sck-paths` cluster was created solely for this lesson and is no longer needed:

```powershell
kind delete cluster --name sck-paths
```

Do not run these cleanup commands against namespaces or clusters shared with other workloads.
