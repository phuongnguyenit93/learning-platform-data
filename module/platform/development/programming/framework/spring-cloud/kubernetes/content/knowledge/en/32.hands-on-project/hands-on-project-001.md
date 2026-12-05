# Deploying Two Services with Multiple Pods in a Dedicated Namespace

This **Comprehensive Hands-On Project** for **SPRING_CLOUD_KUBERNETES** builds two Spring Boot services in the `sck-lab` namespace: `order-api` with two Pods and `catalog-api` with three Pods. You will build container images, deploy Deployments and Services, configure RBAC permissions, load ConfigMaps/Secrets, check health probes, and prove that requests reach multiple backends.

All code, manifests, and commands below are instructions for you to create in a dedicated lab directory. The sample JSON responses and Pod names are illustrative and do not represent evidence of execution on an actual cluster.

## 1. Architecture and Exit Criteria

```mermaid
flowchart LR
    U[Learner machine] -->|port-forward| O[Service order-api]
    subgraph NS[Namespace sck-lab]
        O --> O1[order-api Pod 1]
        O --> O2[order-api Pod 2]
        O1 --> LB[DiscoveryClient and LoadBalancer POD mode]
        O2 --> LB
        LB --> C1[catalog-api Pod 1]
        LB --> C2[catalog-api Pod 2]
        LB --> C3[catalog-api Pod 3]
        CS[Service catalog-api] -. selector and endpoints .-> C1
        CS -. selector and endpoints .-> C2
        CS -. selector and endpoints .-> C3
        CM[ConfigMap and Secret] -. configuration .-> O1
        CM -. configuration .-> C1
    end
    O1 -. read permissions in namespace .-> API[Kubernetes API]
    O2 -. read permissions in namespace .-> API
```

| Component | Role |
| --- | --- |
| `order-api` | Receives order preview requests and calls catalog through Spring Cloud LoadBalancer |
| `catalog-api` | Returns sample product details, the serving Pod name, and configuration revision |
| Two ClusterIP Services | Stable service names and selectors bound to each respective Pod group |
| Two ConfigMaps | Non-sensitive configuration for each application |
| One shared Secret | Dummy token for the internal lab header |
| Two ServiceAccounts | Separate identities; only `order-api` needs to read the Kubernetes API |
| Role and RoleBinding | Restrict `order-api` read permissions within `sck-lab` |

`order-api` uses Fabric8 for discovery, ConfigMap PropertySource, and load balancing. `catalog-api` does not need the Kubernetes SDK: it reads a mounted ConfigMap file and Secret via environment variables. Choose only the features needed for each application; do not add `-all` starters to both. The Fabric8 and Kubernetes Java Client starter families must not be mixed in the same application per the [Spring Cloud Kubernetes documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/getting-started.html).

Namespaces organize and scope many resources. They do not automatically block traffic between namespaces; network isolation requires NetworkPolicy along with a supporting CNI. [Kubernetes documentation on namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

The lab is complete when both Deployments are running with a total of five `Ready` Pods, both Services have accurate endpoints, `order-api` discovers the catalog instances, and business responses show multiple distinct catalog Pod names.

## 2. Preparing the Environment and Project

### 2.1. Tools and Version Matrix

You need JDK 21, Maven, Docker running Linux containers, `kubectl`, and `kind`. Your machine must have enough resources for the cluster and five applications; the manifests request approximately 960 MiB of total memory, excluding Kubernetes system components, the container runtime, and memory usage above requests.

This lab pins Spring Boot `3.5.16`, Spring Cloud BOM `2025.0.3`, and Java 21; this BOM manages Spring Cloud Kubernetes `3.3.3`. This is the version set for reproducing the examples along the 3.3 documentation line. When upgrading to a new generation, update the entire stack according to the compatibility table instead of upgrading individual starters. [Spring Boot 3.5.16](https://github.com/spring-projects/spring-boot/releases/tag/v3.5.16), [BOM 2025.0.3](https://github.com/spring-cloud/spring-cloud-release/blob/v2025.0.3/spring-cloud-dependencies/pom.xml), [Spring Cloud compatibility table](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions).

Commands use PowerShell:

```powershell
java -version
mvn -version
docker version
kubectl version --client
kind version
```

Create the lab cluster if no cluster with the same name exists:

```powershell
kind create cluster --name sck-lab
kubectl --context kind-sck-lab cluster-info
kubectl --context kind-sck-lab get nodes
kubectl --context kind-sck-lab api-resources --api-group=discovery.k8s.io
```

Verify that the `EndpointSlice` API is available. Cluster-mutating commands in this guide specify the context explicitly to avoid targeting the wrong cluster. If `sck-lab` already exists, inspect it rather than deleting and recreating it. [kind quick start guide](https://kind.sigs.k8s.io/docs/user/quick-start/).

### 2.2. Directory Structure to Create

```text
spring-k8s-lab/
  pom.xml
  catalog-api/
    pom.xml
    Dockerfile
    src/main/java/vn/example/catalog/CatalogApplication.java
    src/main/resources/application.yaml
  order-api/
    pom.xml
    Dockerfile
    src/main/java/vn/example/orders/OrderApplication.java
    src/main/java/vn/example/orders/OrderController.java
    src/main/resources/application.yaml
  k8s/
    00-namespace.yaml
    10-rbac.yaml
    20-configmaps.yaml
    21-secret.yaml
    30-catalog.yaml
    31-order.yaml
```

Subsequent build and apply commands run from the `spring-k8s-lab` directory. The code snippets that follow represent the complete contents of the corresponding files, except where instructed to reuse the same contents for two files.

### 2.3. Maven Parent

Contents of `pom.xml` at the lab root:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.16</version>
        <relativePath/>
    </parent>
    <groupId>vn.example</groupId>
    <artifactId>spring-k8s-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <modules>
        <module>catalog-api</module>
        <module>order-api</module>
    </modules>
    <properties>
        <java.version>21</java.version>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <spring-cloud.version>2025.0.3</spring-cloud.version>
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
</project>
```

The BOM manages versions; it does not automatically add every dependency to the runtime of child modules.

## 3. Writing the Catalog Service

### 3.1. Dependencies

Contents of `catalog-api/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>spring-k8s-lab</artifactId>
        <version>1.0.0</version>
    </parent>
    <artifactId>catalog-api</artifactId>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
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

### 3.2. Product API with Pod Information

Contents of `CatalogApplication.java`:

```java
package vn.example.catalog;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@SpringBootApplication
@RestController
public class CatalogApplication {
    private final String podName;
    private final String revision;
    private final String productTitle;
    private final byte[] expectedToken;

    public CatalogApplication(
            @Value("${POD_NAME:local}") String podName,
            @Value("${demo.revision}") String revision,
            @Value("${catalog.product-title}") String productTitle,
            @Value("${lab.shared-token}") String token) {
        this.podName = podName;
        this.revision = revision;
        this.productTitle = productTitle;
        this.expectedToken = token.getBytes(StandardCharsets.UTF_8);
    }

    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }

    @GetMapping("/api/products/{sku}")
    public Product product(
            @PathVariable("sku") String sku,
            @RequestHeader(name = "X-Lab-Token", defaultValue = "") String token) {
        if (!MessageDigest.isEqual(expectedToken, token.getBytes(StandardCharsets.UTF_8))) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        return new Product(sku, productTitle, 129000, podName, revision);
    }

    public record Product(
            String sku, String title, int priceVnd, String servedBy, String configRevision) {
    }
}
```

This is a sample-data catalog: every SKU returns the same illustrative product. The token header simply provides hands-on practice with Secrets and helps detect misconfigurations between the two applications; it does not replace real service authentication and TLS mechanisms in production systems.

### 3.3. Catalog Configuration

Contents of `catalog-api/src/main/resources/application.yaml`:

```yaml
spring:
  application:
    name: catalog-api
  config:
    import: "file:/etc/app-config/application.yaml"
  lifecycle:
    timeout-per-shutdown-phase: 20s
server:
  port: 8080
  shutdown: graceful
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
```

The imported file is mounted from a ConfigMap in the manifest. The token comes from the `LAB_SHARED_TOKEN` environment variable, which maps to the canonical property `lab.shared-token`. Do not place the token in a ConfigMap, response, or log.

## 4. Writing the Order Service

### 4.1. Dependencies

Contents of `order-api/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>spring-k8s-lab</artifactId>
        <version>1.0.0</version>
    </parent>
    <artifactId>order-api</artifactId>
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
```

### 4.2. RestTemplate with LoadBalancer

Contents of `OrderApplication.java`:

```java
package vn.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

@SpringBootApplication
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }

    @Bean
    @LoadBalanced
    RestTemplate catalogRestTemplate() {
        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(2000);
        factory.setReadTimeout(3000);
        return new RestTemplate(factory);
    }
}
```

`@LoadBalanced` applies instance selection to the Spring-managed `RestTemplate`. The code uses the service ID `catalog-api`; do not hardcode Pod IPs in Java. [Spring Cloud Commons documentation on load-balanced HTTP clients](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/common-abstractions.html).

### 4.3. Business Endpoint and Discovery Observation Endpoint

Contents of `OrderController.java`:

```java
package vn.example.orders;

import java.util.List;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class OrderController {
    private final RestTemplate restTemplate;
    private final DiscoveryClient discoveryClient;
    private final String podName;
    private final String revision;
    private final String banner;
    private final String token;

    public OrderController(
            RestTemplate restTemplate,
            DiscoveryClient discoveryClient,
            @Value("${POD_NAME:local}") String podName,
            @Value("${demo.revision}") String revision,
            @Value("${order.banner}") String banner,
            @Value("${lab.shared-token}") String token) {
        this.restTemplate = restTemplate;
        this.discoveryClient = discoveryClient;
        this.podName = podName;
        this.revision = revision;
        this.banner = banner;
        this.token = token;
    }

    @GetMapping("/api/orders/preview/{sku}")
    public Preview preview(@PathVariable("sku") String sku) {
        var headers = new HttpHeaders();
        headers.set("X-Lab-Token", token);
        try {
            Product product = restTemplate.exchange(
                    "http://catalog-api/api/products/{sku}",
                    HttpMethod.GET,
                    new HttpEntity<>(null, headers),
                    Product.class,
                    sku).getBody();
            if (product == null) {
                throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Catalog returned empty body");
            }
            return new Preview(podName, banner, revision, product);
        } catch (RestClientException | IllegalStateException exception) {
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE, "Unable to call catalog-api", exception);
        }
    }

    @GetMapping("/internal/catalog-instances")
    public List<Endpoint> instances() {
        return discoveryClient.getInstances("catalog-api").stream()
                .map(instance -> new Endpoint(
                        instance.getHost(), instance.getPort(), instance.isSecure()))
                .toList();
    }

    public record Product(
            String sku, String title, int priceVnd, String servedBy, String configRevision) {
    }

    public record Preview(
            String orderPod, String banner, String orderConfigRevision, Product product) {
    }

    public record Endpoint(String host, int port, boolean secure) {
    }
}
```

The `/internal/catalog-instances` endpoint exposes internal addresses for lab diagnostics. In real deployments, restrict or remove this endpoint according to operational requirements.

### 4.4. Order Configuration

Contents of `order-api/src/main/resources/application.yaml`:

```yaml
spring:
  application:
    name: order-api
  config:
    import: "kubernetes:"
  lifecycle:
    timeout-per-shutdown-phase: 20s
  cloud:
    kubernetes:
      client:
        namespace: ${POD_NAMESPACE}
      config:
        namespace: ${POD_NAMESPACE}
        sources:
          - name: order-api
        fail-fast: true
      secrets:
        enabled: false
      discovery:
        all-namespaces: false
        namespaces:
          - ${POD_NAMESPACE}
        use-endpoint-slices: true
        primary-port-name: http
      loadbalancer:
        mode: POD
    loadbalancer:
      cache:
        enabled: false
server:
  port: 8080
  shutdown: graceful
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
```

Here `kubernetes:` loads the PropertySource through Spring Cloud Kubernetes; legacy bootstrap is not enabled simultaneously. [Kubernetes PropertySource documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

The discovery scope is the namespace received via the Downward API. This lab selects EndpointSlice, so permissions on the `discovery.k8s.io` API group are required; verify against the [DiscoveryClient documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

`POD` mode selects instances through DiscoveryClient. `SERVICE` mode uses the Service path and is a separate experiment. [LoadBalancer for Kubernetes documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html).

Disabling the Spring Cloud LoadBalancer cache removes one caching layer during Pod scale-up/scale-down tests; discovery still requires convergence time. `secrets.enabled: false` disables Spring Cloud Kubernetes's Secret PropertySource, which does not prevent Kubernetes from injecting Secret keys into the container's environment variables.

## 5. Building the Two Images

Create a `Dockerfile` with the same contents in both `catalog-api` and `order-api`:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/*.jar app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

From the lab root:

```powershell
mvn -B package
docker build -t catalog-api:lab-001 ./catalog-api
docker build -t order-api:lab-001 ./order-api
kind load docker-image catalog-api:lab-001 order-api:lab-001 --name sck-lab
```

Both modules must produce executable JARs before building images. Loading images into kind allows nodes to use local images; the tag is not `latest` and the manifests will use `IfNotPresent`. For remote clusters, push images to a registry accessible by the nodes and update the image references accordingly.

## 6. Declaring Namespace, Identities, and Configuration

### 6.1. Dedicated Namespace

Contents of `k8s/00-namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-lab
  labels:
    app.kubernetes.io/part-of: sck-lab
```

All namespaced resources in the subsequent files explicitly specify `namespace: sck-lab`. Using a dedicated namespace makes observation, permission scoping, and lab cleanup easier without hunting for individual resources in `default`.

### 6.2. RBAC for Only the Application That Needs the API

Contents of `k8s/10-rbac.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: sck-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-api
  namespace: sck-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-api-reader
  namespace: sck-lab
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-api-reader
  namespace: sck-lab
subjects:
  - kind: ServiceAccount
    name: order-api
    namespace: sck-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-api-reader
```

This Role grants permissions for EndpointSlice-based discovery and reading ConfigMaps during configuration loading; it grants no write permissions and no Secret read permissions. If switching to Endpoints-based discovery, evaluate permissions on the `endpoints` resource in the core API instead of treating the two resources as the same.

`catalog-api` has no RoleBinding and does not mount a ServiceAccount token. Its ConfigMap volume and Secret environment variable are provided to the container by Kubernetes; the application does not need to call the API itself to retrieve those values. Verify permissions by identity, resource, verb, and namespace rather than granting broad permissions for testing. [RBAC documentation](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 6.3. Two ConfigMaps

Contents of `k8s/20-configmaps.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-api
  namespace: sck-lab
data:
  application.yaml: |-
    demo:
      revision: "catalog-v1"
    catalog:
      product-title: "Spring Hands-On Handbook"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-api
  namespace: sck-lab
data:
  application.yaml: |-
    demo:
      revision: "order-v1"
    order:
      banner: "Lab order preview"
```

The same resource type is consumed through two paths: a file mount in catalog and the Spring Cloud Kubernetes API in order. Do not confuse updated ConfigMap data with updated beans inside a running process. [ConfigMap documentation](https://kubernetes.io/docs/concepts/configuration/configmap/).

### 6.4. Dummy Secret for the Lab

Contents of `k8s/21-secret.yaml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: lab-shared-token
  namespace: sck-lab
type: Opaque
stringData:
  token: "lab-only-change-me"
```

The value above is public and serves solely as dummy data for practice. For real data, inject Secrets through your environment's secret management workflow and never store real credentials in source code. Using a Secret does not mean data is automatically securely encrypted just because it is base64-encoded. [Kubernetes Secret documentation](https://kubernetes.io/docs/concepts/configuration/secret/).

## 7. Declaring Deployments and Services

### 7.1. Catalog: Three Replicas, Configuration via Volume

Contents of `k8s/30-catalog.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: sck-lab
spec:
  replicas: 3
  minReadySeconds: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
        app.kubernetes.io/part-of: sck-lab
    spec:
      serviceAccountName: catalog-api
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: catalog-api:lab-001
          imagePullPolicy: IfNotPresent
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: LAB_SHARED_TOKEN
              valueFrom:
                secretKeyRef:
                  name: lab-shared-token
                  key: token
          volumeMounts:
            - name: app-config
              mountPath: /etc/app-config
              readOnly: true
          resources:
            requests:
              cpu: 100m
              memory: 192Mi
            limits:
              cpu: 500m
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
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
      volumes:
        - name: app-config
          configMap:
            name: catalog-api
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: sck-lab
spec:
  type: ClusterIP
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 8080
      targetPort: http
```

The entire directory is mounted to provide `/etc/app-config/application.yaml`. This lab does not use `subPath` and does not add a hot-refresh mechanism to catalog.

### 7.2. Order: Two Replicas, API Token, and Explicit Namespace

Contents of `k8s/31-order.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: sck-lab
spec:
  replicas: 2
  minReadySeconds: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
        app.kubernetes.io/part-of: sck-lab
    spec:
      serviceAccountName: order-api
      automountServiceAccountToken: true
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: order-api:lab-001
          imagePullPolicy: IfNotPresent
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: LAB_SHARED_TOKEN
              valueFrom:
                secretKeyRef:
                  name: lab-shared-token
                  key: token
          resources:
            requests:
              cpu: 100m
              memory: 192Mi
            limits:
              cpu: 500m
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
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
---
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: sck-lab
spec:
  type: ClusterIP
  selector:
    app: order-api
  ports:
    - name: http
      port: 8080
      targetPort: http
```

`Deployment.spec.selector`, the labels in the Pod template, and the Service selector must align for each application. Do not share a common selector across both order and catalog. A Service provides a stable address, whereas Pod IPs can change when Pods are replaced. [Kubernetes Service documentation](https://kubernetes.io/docs/concepts/services-networking/service/).

### 7.3. Probe Semantics

| Probe | Purpose in Lab |
| --- | --- |
| Startup | Gives the application time to start before liveness/readiness checks begin |
| Readiness | Determines whether the Pod is ready based on the readiness health group |
| Liveness | Detects conditions requiring a container restart based on the liveness health group |

The `/actuator/health/liveness` and `/actuator/health/readiness` groups are provided by Spring Boot Actuator when probes are enabled. [Actuator documentation](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html). Kubernetes uses probes to determine readiness or trigger container restarts depending on probe type. [Startup, readiness, and liveness probes documentation](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Do not include catalog reachability in order's liveness probe. A temporarily unavailable backend should not cause all order containers to continuously restart. With the configuration in this lab, `Ready` does not yet prove that business calls to catalog succeed; you must call the business endpoint to verify further.

## 8. Deploying in Order and Reading Status

From the lab root directory:

```powershell
kubectl --context kind-sck-lab apply -f k8s/00-namespace.yaml
kubectl --context kind-sck-lab -n sck-lab apply -f k8s/10-rbac.yaml
kubectl --context kind-sck-lab -n sck-lab apply -f k8s/20-configmaps.yaml
kubectl --context kind-sck-lab -n sck-lab apply -f k8s/21-secret.yaml
kubectl --context kind-sck-lab -n sck-lab apply -f k8s/30-catalog.yaml
kubectl --context kind-sck-lab -n sck-lab rollout status deployment/catalog-api --timeout=240s
kubectl --context kind-sck-lab -n sck-lab apply -f k8s/31-order.yaml
kubectl --context kind-sck-lab -n sck-lab rollout status deployment/order-api --timeout=240s
```

Waiting for catalog first makes the initial business verification easier to interpret. Once manifests are created and verified, subsequent applies can be orchestrated by your corresponding pipeline.

Inspect status:

```powershell
kubectl --context kind-sck-lab -n sck-lab get deployments
kubectl --context kind-sck-lab -n sck-lab get pods -o wide
kubectl --context kind-sck-lab -n sck-lab get services
kubectl --context kind-sck-lab -n sck-lab get endpointslices -l kubernetes.io/service-name=catalog-api -o yaml
```

Expected steady-state output:

```text
DEPLOYMENT    READY   UP-TO-DATE   AVAILABLE
catalog-api   3/3     3            3
order-api     2/2     2            2
```

For EndpointSlices, cross-check total endpoints and ready conditions against the actual Pods; a single Service can have multiple slices. Seeing a Service name alone does not prove the Service has backends.

Having multiple Pods on one node helps practice Pod replacement and load balancing. It does not prove node failure tolerance; a default kind cluster may only have a single node.

## 9. Proving Discovery and Multi-Pod Serving

### 9.1. Accessing Order via port-forward

Open a terminal on your machine and keep the command running:

```powershell
kubectl --context kind-sck-lab -n sck-lab port-forward service/order-api 18080:8080
```

In another terminal:

```powershell
curl.exe --fail-with-body -sS http://127.0.0.1:18080/actuator/health/readiness
curl.exe --fail-with-body -sS http://127.0.0.1:18080/internal/catalog-instances
curl.exe --fail-with-body -sS http://127.0.0.1:18080/api/orders/preview/book-001
```

Sample business response:

```json
{
  "orderPod": "order-api-6c7d8c9b6b-alpha",
  "banner": "Lab order preview",
  "orderConfigRevision": "order-v1",
  "product": {
    "sku": "book-001",
    "title": "Spring Hands-On Handbook",
    "priceVnd": 129000,
    "servedBy": "catalog-api-7f8c6d5d9b-bravo",
    "configRevision": "catalog-v1"
  }
}
```

The discovery endpoint should return the expected catalog host/port entries, typically three addresses in the steady state of this lab. Cross-check them with Pod IPs and EndpointSlices; do not merely count elements while Pods are transitioning states.

### 9.2. Sending Multiple Requests and Grouping by Backend

In PowerShell:

```powershell
$rows = 1..24 | ForEach-Object {
    $reply = Invoke-RestMethod 'http://127.0.0.1:18080/api/orders/preview/book-001'
    [pscustomobject]@{
        OrderPod = $reply.orderPod
        CatalogPod = $reply.product.servedBy
        OrderRevision = $reply.orderConfigRevision
        CatalogRevision = $reply.product.configRevision
    }
}
$rows | Format-Table
$rows | Group-Object CatalogPod | Select-Object Name,Count
```

In steady state, expect to see multiple catalog Pod names. Exact even distribution in a small sample or a fixed order is not guaranteed. If only one backend ever responds, check discovery, the count of ready endpoints, and whether the injected `RestTemplate` is the `@LoadBalanced` bean.

**Port-forwarding to a Service selects a single Pod to forward to**, and does not measure load balancing across both order Pods. Therefore, seeing `orderPod` remain unchanged in the loop is normal. Variation in `product.servedBy` proves order's LoadBalancer call layer to catalog.

### 9.3. Checking the Remaining Order Pod

List the two order Pods and identify the one different from the `orderPod` already seen. In a new terminal, replace the placeholder with the real Pod name:

```powershell
kubectl --context kind-sck-lab -n sck-lab get pods -l app=order-api -o wide
kubectl --context kind-sck-lab -n sck-lab port-forward 'pod/<remaining-order-Pod>' 18081:8080
```

Call on the new port:

```powershell
curl.exe --fail-with-body -sS http://127.0.0.1:18081/internal/catalog-instances
curl.exe --fail-with-body -sS http://127.0.0.1:18081/api/orders/preview/book-001
```

You should see the corresponding order Pod name and a successful business response. One healthy Pod alone does not prove the remaining replica is configured properly.

## 10. Verifying RBAC and Secret Boundaries

For a user with impersonation permissions in the lab cluster:

```powershell
kubectl --context kind-sck-lab auth can-i list services --as=system:serviceaccount:sck-lab:order-api -n sck-lab
kubectl --context kind-sck-lab auth can-i watch endpointslices.discovery.k8s.io --as=system:serviceaccount:sck-lab:order-api -n sck-lab
kubectl --context kind-sck-lab auth can-i get configmap/order-api --as=system:serviceaccount:sck-lab:order-api -n sck-lab
kubectl --context kind-sck-lab auth can-i get secrets --as=system:serviceaccount:sck-lab:order-api -n sck-lab
kubectl --context kind-sck-lab auth can-i list services --as=system:serviceaccount:sck-lab:catalog-api -n sck-lab
kubectl --context kind-sck-lab auth can-i list services --as=system:serviceaccount:sck-lab:order-api -n default
```

With the declared permissions and no extra bindings, the first three commands return `yes`, and the last three return `no`. If the caller lacks impersonation permissions, resolve that message first; do not interpret an impersonation error as a permission result for the target ServiceAccount.

Order can still send the token header despite having no GET Secret permission through the Kubernetes API. The token is injected into an environment variable via `secretKeyRef` when the container is created; this is a different distribution path from Spring Cloud Kubernetes reading the Secret API.

You can verify that catalog rejects requests without the token by port-forwarding a catalog Pod or Service to a separate port:

```powershell
kubectl --context kind-sck-lab -n sck-lab port-forward service/catalog-api 18082:8080
```

In another terminal:

```powershell
curl.exe -i http://127.0.0.1:18082/api/products/book-001
```

Expect HTTP `401`. The flow through order still succeeds because order sends the token. Do not print the token to logs or endpoints just to prove it was injected.

## 11. Scaling Pod Counts and Observing Recovery

### 11.1. Scale Catalog to Four Replicas

```powershell
kubectl --context kind-sck-lab -n sck-lab scale deployment/catalog-api --replicas=4
kubectl --context kind-sck-lab -n sck-lab rollout status deployment/catalog-api --timeout=240s
kubectl --context kind-sck-lab -n sck-lab get pods -l app=catalog-api -o wide
```

Call `/internal/catalog-instances` on **both** order Pods after convergence time. Verify the new endpoint appears and send more business requests until the new backend is observed. Record the transition time from when the Pod becomes `Ready` until the application sees the endpoint; do not assume it is zero.

Return the lab to three replicas:

```powershell
kubectl --context kind-sck-lab -n sck-lab scale deployment/catalog-api --replicas=3
kubectl --context kind-sck-lab -n sck-lab rollout status deployment/catalog-api --timeout=240s
```

The scale command alters cluster state. `30-catalog.yaml` still specifies `replicas: 3`; a subsequent apply of that file may reset the replica count to the value in the file. In real operations, keep declarative state and replica management consistent.

### 11.2. Deleting a Catalog Pod for Deployment Replacement

In the lab:

```powershell
$victim = kubectl --context kind-sck-lab -n sck-lab get pods -l app=catalog-api -o jsonpath='{.items[0].metadata.name}'
kubectl --context kind-sck-lab -n sck-lab get pod $victim -o wide
kubectl --context kind-sck-lab -n sck-lab delete pod $victim
kubectl --context kind-sck-lab -n sck-lab rollout status deployment/catalog-api --timeout=240s
kubectl --context kind-sck-lab -n sck-lab get pods -l app=catalog-api -o wide
```

Only execute this after confirming the variable holds a single lab catalog Pod. The Deployment creates a replacement Pod to maintain the desired replica count. [Deployment documentation for stateless applications](https://kubernetes.io/docs/tasks/run-application/run-stateless-application-deployment/).

Compare old and new names/IPs in discovery and send requests again. During the transition window, request errors can occur due to active connections or unconverged endpoint data; this lab does not configure retries or circuit breakers to guarantee every request succeeds.

If a port-forward session disconnects because its bound Pod was replaced, reopen the port-forward. Do not mistake a failure on this diagnostic path for the entire Service being down.

### 11.3. Distinguishing Pod Health from Business Health

Optional lab test: scale catalog to `0`, observe both order Pods, and call the business endpoint. Order may still show `Ready` according to its probes while calls to catalog fail. After recording observations, scale catalog back to `3`, wait for rollout, and re-verify.

Do not treat `Ready` as sole proof for the entire service chain. At the same time, do not wire every remote dependency into liveness to mask gaps in business observability.

## 12. Updating Configuration via the Chosen Mechanism

This lab uses startup-time bean configuration and updates via rollout. It does not deploy Configuration Watcher, expose `/actuator/refresh`, or add refresh scope.

Edit the **source file** `k8s/20-configmaps.yaml`:

- Change `catalog-v1` to `catalog-v2`, and change the product title if you want clearer observation.
- Change `order-v1` to `order-v2`, and change the banner.

Apply and perform controlled Pod replacement:

```powershell
kubectl --context kind-sck-lab -n sck-lab apply -f k8s/20-configmaps.yaml
kubectl --context kind-sck-lab -n sck-lab rollout restart deployment/catalog-api
kubectl --context kind-sck-lab -n sck-lab rollout status deployment/catalog-api --timeout=240s
kubectl --context kind-sck-lab -n sck-lab rollout restart deployment/order-api
kubectl --context kind-sck-lab -n sck-lab rollout status deployment/order-api --timeout=240s
```

Reopen port-forward if old sessions were bound to replaced Pods. Confirm both order Pods return `order-v2`, and called catalog Pods return `catalog-v2` along with the new business values. During a rolling update, both revisions may be observed simultaneously; conclude completion only after all desired replicas have updated.

Updating a ConfigMap on the API or inside a volume does not automatically rebind `@Value` fields on singletons. Secrets injected via environment variables also require new containers to pick up updated values. If rotating a shared token, design an overlapping compatibility window between sender and receiver; rotating one side arbitrarily can cause temporary `401` errors.

Once the baseline deployment path succeeds, you can extend it with Configuration Watcher and `@RefreshScope`/`@ConfigurationProperties`. That requires adding permissions, securing refresh endpoints, and verifying each replica. You do not need a broker or Watcher merely to achieve this lab's goal of deploying two services.

## 13. Troubleshooting by Failure Layer

| Symptom | Next Check |
| --- | --- |
| `ImagePullBackOff` | Was the image loaded into the right kind cluster, with the right tag and pull policy? |
| Pod `Pending` | Events, node resources, CPU/memory requests, and scheduling conditions |
| `CreateContainerConfigError` | Do the Secret/ConfigMap exist in the right namespace with the expected keys? |
| `CrashLoopBackOff` in catalog | File import path, volume mount, required properties, startup logs |
| `CrashLoopBackOff` in order | Config Data, namespace env var, RBAC, and Kubernetes API connectivity |
| Probe failure | Correct port/path, Actuator probes, startup errors, and startup duration |
| Service has no endpoints | Selector, Pod labels, readiness, and EndpointSlices |
| Discovery misses catalog | Namespace, list/watch permissions, EndpointSlice API, and discovery logs |
| Direct call to catalog returns `401` | Missing/incorrect token header; health probes do not require that header |
| Order returns `503` | No instances available or downstream call error; check logs and discovery before altering RBAC |
| Only one catalog Pod responds | Ready endpoint count, `@LoadBalanced` bean, mode, and number of observed requests |
| ConfigMap updated but stale response | Beans not recreated, rollout incomplete, hitting old Pod, or another config source taking precedence |

Sample inspection commands:

```powershell
kubectl --context kind-sck-lab -n sck-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context kind-sck-lab -n sck-lab describe pod '<pod-name-to-inspect>'
kubectl --context kind-sck-lab -n sck-lab logs '<pod-name-to-inspect>' --tail=100
kubectl --context kind-sck-lab -n sck-lab logs '<pod-name-to-inspect>' --previous --tail=100
```

Replace the placeholder with a real Pod name. `--previous` is only useful when a previous container instance exists. Record the resource, namespace, verb, and status code; do not enable full header logging containing tokens.

Kubernetes RBAC controls API server calls. It cannot fix Service selectors, HTTP ports, or business tokens. Keep diagnostic layers separate to avoid changing multiple configurations at once.

## 14. Acceptance and Environment Cleanup

Record evidence before cleaning up:

| Criterion | Evidence to Save |
| --- | --- |
| Dedicated namespace | All application resources reside in `sck-lab` |
| Sufficient replicas | Catalog `3/3`, order `2/2` in steady state |
| Service targets correct backends | Selectors, Pod IPs, and ready endpoints match |
| Scoped discovery | Both order Pods find only catalog in the lab namespace |
| Multiple backends actually serve | Grouping responses by `product.servedBy` shows multiple Pod names |
| Both frontends operate | Direct responses from each order Pod show their respective names |
| Least-privilege permissions | Order reads required resources and has no GET Secret permission per the lab Role |
| Recovery after Pod replacement | New Pod appears, discovery converges, business requests succeed again |
| Mechanism-matched config update | New revision observed across every replica after rollout |

Save the image tags, replica counts, revisions, and measurement limitations. Five Pods on one node do not prove node fault tolerance; successful lab requests do not substitute for load testing or production security policies.

When finished, stop port-forward sessions with `Ctrl+C`. Verify the right lab namespace before deleting:

```powershell
kubectl --context kind-sck-lab get namespace sck-lab
kubectl --context kind-sck-lab -n sck-lab get deployments,services,configmaps,secrets
kubectl --context kind-sck-lab delete namespace sck-lab
```

The final command deletes all resources in the lab namespace. Use it only when this is a dedicated lab environment and no data needs to be preserved. If you want to keep the state for further practice, stop after saving evidence and leave the namespace intact.
