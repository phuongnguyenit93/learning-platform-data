# When Kubernetes Service, DNS, and Volume-Based Configuration Are Enough

## Goal of the Architecture Decision

In the **Architecture Decisions** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson helps determine when a Spring application can rely on Kubernetes Services, DNS, and configuration files mounted into the Pod to meet deployment requirements.

This approach fits when the application calls a known set of services through stable addresses, does not need to select Pods itself using metadata, and can receive new configuration through a controlled rollout. Spring Boot provides the HTTP client, configuration file reading mechanism, and health endpoints; Kubernetes provides routing to backends along with delivering ConfigMaps and Secrets into containers.

After this lesson, you will be able to explain the boundary of responsibilities between the platform and the application, build an illustrative configuration, verify behavior when replacing Pods or configuration, and document the conditions required to revisit the decision. Components such as DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher will be evaluated against specific requirements.

The Spring examples use Java 17 and Spring Boot 3.5 / Spring Framework 6.2 APIs. This is illustrative architectural material and has not been executed on your cluster.

## 1. What Requirements Does "Enough" Mean Satisfying?

Evaluate each requirement rather than counting microservices:

| Question | Condition suited for Service/DNS and volumes |
| --- | --- |
| What does the application need to locate? | A known service address, such as `inventory-api` |
| Who selects the backend? | The cluster's Service mechanism can handle the call path |
| Does it need to know individual Pods? | No need for an instance list or per-instance metadata |
| When must new configuration take effect? | Can happen via starting new Pods and rollout |
| Must configuration change strictly simultaneously? | A designed transition window is acceptable |
| Does the application need to read the Kubernetes API? | Not needed for calling services and reading mounted files |
| What are the observability requirements? | Can measure call paths, health, and config version without querying the API from the app |

For example, an order-processing API needs to call inventory through a stable Service; operational configuration changes a few times per release and can be rolled out. That set of requirements can be met by the Kubernetes platform together with Spring Boot.

Conversely, a requirement to "route each request based on a Pod label that changes at runtime" or "apply new configuration without replacing Pods within a very short latency window" needs further analysis. That is a difference in required behavior, not merely a difference in scale.

Set measurable criteria. For example, "configuration takes effect after rollout completes" is clear enough to verify; "configuration must sync automatically" is missing a deadline, mechanism, and replica scope.

## 2. Which Part of the Call Path Do Service and DNS Handle?

### 2.1. Stable address for the backend set

Suppose `orders-api` calls `inventory-api` in the `shop` namespace:

```mermaid
flowchart LR
    A[orders-api: standard HTTP client] --> B[DNS of inventory-api]
    B --> C[ClusterIP and Service port]
    C --> D[Backend inventory Pod 1]
    C --> E[Backend inventory Pod 2]
    F[Readiness and selector] --> C
```

A standard Service has DNS pointing to a ClusterIP. Replacing Pods does not require the calling application to track each new Pod IP, as long as the Service and corresponding network path continue working. [Kubernetes DNS for Services](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/#a-aaaa-records)

Example Service for a backend with a business listener on `8080`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-api
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: inventory-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

The HTTP client calls Service port `80`, while Kubernetes forwards to the backend's target port `8080`. Do not combine a Service's DNS name with an arbitrary container port and assume they are equivalent. [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/#defining-a-service)

Name forms to distinguish:

| Address | Meaning |
| --- | --- |
| `inventory-api` | Short name, resolved according to the Pod's namespace and search domains |
| `inventory-api.shop` | Explicitly specifies namespace `shop` in a standard Kubernetes DNS environment |
| `inventory-api.shop.svc.cluster.local` | Fully qualified name when the cluster domain is `cluster.local` |
| `10.x.x.x` of a Pod | Instance address tied to a Pod's lifecycle, not a stable service address |

Examples in this lesson use `cluster.local`; replace with your actual cluster domain if the environment uses another value. Cluster-internal DNS is also not automatically reachable from machines outside the cluster.

A port named `http` may have an SRV record, but a standard HTTP client will not automatically query SRV records to discover the port for your URL. You must still configure the right address and Service port.

### 2.2. HTTP client uses DNS without querying the Kubernetes API

The application can use `RestClient`, `WebClient`, or an HTTP library suited to the current call path. With a standard DNS URL, the environment's resolver handles the name; the application does not need to call `DiscoveryClient.getInstances(...)` just to send a request to a Service.

Spring Boot provides builders for built-in HTTP clients. [Spring Boot REST Clients](https://docs.spring.io/spring-boot/3.5/reference/io/rest-client.html)

In this decision:

- The URL contains a DNS name resolvable inside the Pod.
- The client is configured with the application's timeouts and error handling.
- `@LoadBalanced` is not attached to the example's builder.
- The URL hostname is not interpreted as a service ID for Spring Cloud instance selection.

The same string `inventory-api` can appear in both models, but the resolution path differs. When diagnosing issues, you must know whether a request goes through DNS or a client-side discovery mechanism.

### 2.3. Service load balancing has limitations that must be accepted

A Service does not promise to distribute every HTTP request evenly across Pods. Persistent connections, HTTP/2, connection pools, and network mechanism characteristics all affect load distribution. An established connection that already picked a backend is not automatically switched to another backend just because the next request begins. [Virtual IPs and Service Proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/)

Therefore, the criterion "when replacing Pods, the caller continues reaching the service via the Service address after the transition" differs from "each request alternates evenly between two Pods".

Do not add client-side load balancing solely because a single observation shows one Pod receiving more requests. First inspect connections, actual load, and distribution requirements. If per-request instance selection control is needed, treat that as a separate requirement to evaluate solutions against.

### 2.4. Headless Services are a different situation

With a headless Service, DNS can return a set of Pod addresses rather than a ClusterIP. The caller or protocol library must consume that address set appropriately.

Consequently, conclusions about ClusterIP Services in this lesson do not automatically apply to headless Services, peer discovery mechanisms, or protocols requiring individual member awareness. You must inspect the resolver, caching, and reconnect behavior of the protocol library in use.

## 3. Volumes Provide Data; Spring Decides When to Use It

### 3.1. Two file formats well-suited to Spring Boot

Kubernetes can mount a ConfigMap as a YAML file and a Secret as key-based files. Spring Boot reads them with Config Data:

```yaml
spring:
  application:
    name: orders-api
  config:
    import:
      - "file:/etc/orders-config/application.yaml"
      - "configtree:/etc/orders-secrets/"
```

The two imports have different meanings:

| Import | Interpretation |
| --- | --- |
| `file:.../application.yaml` | Parses the file contents as a YAML configuration document |
| `configtree:.../` | Filenames and directories form the property name; file contents are the value |

For example, `/etc/orders-secrets/partner.token` becomes property `partner.token` with the configtree import above. Do not treat Secret file contents as Base64 that the application needs to decode again: mounted files already deliver the data decoded by Kubernetes from the Secret object. [Spring Boot Configuration Trees](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.files.configtree)

The example intentionally omits `optional:` for these two required sources. An import finding a file does not mean every property is valid; the application still needs validation or required-value checks.

### 3.2. Three non-identical points in time

```mermaid
flowchart TD
    A[Configuration resource is created or modified] --> B[Kubernetes prepares or updates volume]
    B --> C[File is present in container]
    C --> D[Application reads and binds data]
    D --> E[Client, bean, and business logic use that value]
```

An event at the first step does not guarantee all subsequent steps have occurred. With startup-loaded configuration, the application reads sources and initializes beans; a later file change does not automatically recreate a client holding values in memory.

A mutable ConfigMap mounted as a volume can be updated after a propagation delay; environment variables from a ConfigMap do not automatically update in a running process. Mounting via `subPath` also does not receive ConfigMap updates like a normal volume mount. [Mounted ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically)

Secret volumes have a similar eventual-update mechanism and also share the `subPath` limitation. [Secrets as files](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod)

"The file can be updated" and "the application supports hot reload" are two separate properties. When the architecture chooses rollout, make clear that this is the mechanism for adopting new configuration, rather than expecting an unimplemented refresh behavior.

### 3.3. Using versioned configuration for verifiable rollouts

A suitable option is creating versioned resources, such as:

```text
orders-config-prod-v1
orders-credentials-prod-v1
```

Each Pod release references a defined source set. When a change is needed, create the v2 set and update the references in the Pod template.

You can set `immutable: true` so the data of released resources cannot be mutated. Then changing configuration means creating new resources rather than editing v1 data. [Immutable ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/#immutable-configmaps), [Immutable Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#immutable-secrets)

This is a release convention, not a mandatory rule for every application. The benefit to evaluate is being able to identify each Pod's exact dataset and roll back to a known version.

## 4. Deployment Example with Spring Boot and Kubernetes Resources

The example assumes a lab namespace `shop` already exists, with backend `inventory-api` having Ready Pods listening on port `8080`. NetworkPolicy and DNS in the environment allow the described call path. Images in the manifests are placeholder names to replace with images you built.

### 4.1. Dependencies and configuration in the orders-api JAR

The application needs Spring Boot web and Actuator; no Spring Cloud Kubernetes starter is required for the features in this example. The corresponding dependencies in a Boot-managed project:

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
</dependencies>
```

`application.yaml` packaged inside the application:

```yaml
spring:
  application:
    name: orders-api
  config:
    import:
      - "file:/etc/orders-config/application.yaml"
      - "configtree:/etc/orders-secrets/"
  lifecycle:
    timeout-per-shutdown-phase: 20s

server:
  port: 8080
  shutdown: graceful

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
```

Place the following classes under a package scanned by the project's `@SpringBootApplication` class. Manifest namespace and Java package are two independent concepts.

### 4.2. HTTP client with URL from file and token from Secret

```java
package example.orders;

import java.net.URI;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class InventoryClient {

    private final RestClient client;

    public InventoryClient(
            RestClient.Builder builder,
            @Value("${app.inventory-base-url}") URI baseUrl,
            @Value("${partner.token}") String token) {
        if (token.isBlank()) {
            throw new IllegalStateException("partner.token has not been provided");
        }

        SimpleClientHttpRequestFactory factory =
                new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(2000);
        factory.setReadTimeout(3000);

        this.client = builder
                .requestFactory(factory)
                .baseUrl(baseUrl.toString())
                .defaultHeader(HttpHeaders.AUTHORIZATION, "Bearer " + token)
                .build();
    }

    public InventoryReply ping() {
        InventoryReply reply = client.get()
                .uri("/api/inventory/ping")
                .retrieve()
                .body(InventoryReply.class);

        if (reply == null || !"inventory".equals(reply.component())) {
            throw new IllegalStateException("Inventory response does not match contract");
        }
        return reply;
    }

    public record InventoryReply(String component, String pod) {
    }
}
```

The two timeouts are illustrative values, expressed in milliseconds in the API used. They do not represent the total time budget of a business operation. When an application has multiple call layers or retries, design deadlines and budgets accordingly. [SimpleClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/http/client/SimpleClientHttpRequestFactory.html)

The HTTP example clearly illustrates Service port and backend port. Decisions on TLS/mTLS, identity, and business authorization must follow deployment requirements; using DNS does not automatically provide authentication or encryption.

### 4.3. Observation endpoints of orders-api

```java
package example.orders;

import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrdersProbeController {

    private final InventoryClient inventory;
    private final String configVersion;
    private final String credentialKeyId;

    public OrdersProbeController(
            InventoryClient inventory,
            @Value("${app.config-version}") String configVersion,
            @Value("${partner.key-id}") String credentialKeyId) {
        this.inventory = inventory;
        this.configVersion = configVersion;
        this.credentialKeyId = credentialKeyId;
    }

    @GetMapping("/lab/upstream")
    public InventoryClient.InventoryReply upstream() {
        return inventory.ping();
    }

    @GetMapping("/lab/config-version")
    public Map<String, String> configurationVersion() {
        return Map.of(
                "pod", System.getenv().getOrDefault("HOSTNAME", "local"),
                "configVersion", configVersion,
                "credentialKeyId", credentialKeyId);
    }
}
```

`partner.key-id` is a public lab marker, not a token. Endpoints never return Secret contents or an HTTP client containing credentials.

The illustrative inventory backend needs to return JSON with `component` equal to `inventory` and a `pod` field. It can use a simple controller in **a separate inventory application**:

```java
package example.inventory;

import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class InventoryProbeController {

    @GetMapping("/api/inventory/ping")
    public Map<String, String> ping() {
        return Map.of(
                "component", "inventory",
                "pod", System.getenv().getOrDefault("HOSTNAME", "local"));
    }
}
```

The sample inventory controller only returns verification data and does not yet validate the token. HTTP success in this example must not be used to conclude that credentials were verified by a real service.

### 4.4. Versioned mounted ConfigMap and Secret

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config-prod-v1
  namespace: shop
immutable: true
data:
  application.yaml: |
    app:
      inventory-base-url: "http://inventory-api.shop.svc.cluster.local:80"
      config-version: cfg-v1
---
apiVersion: v1
kind: Secret
metadata:
  name: orders-credentials-prod-v1
  namespace: shop
type: Opaque
immutable: true
stringData:
  partner.token: "fake-token-for-architecture-lab"
  partner.key-id: "lab-key-v1"
```

The token above is dummy data. When the application reads file `partner.token`, it receives the token string, whereas the key in the ConfigMap contains an entire YAML file. Do not use the same import mechanism for both data formats.

### 4.5. Pod needs no API read permissions to read mounted volumes

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: shop
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: registry.example.com/learning/orders-api:volume-v1
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
          volumeMounts:
            - name: app-config
              mountPath: /etc/orders-config
              readOnly: true
            - name: app-secrets
              mountPath: /etc/orders-secrets
              readOnly: true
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
            name: orders-config-prod-v1
            items:
              - key: application.yaml
                path: application.yaml
        - name: app-secrets
          secret:
            secretName: orders-credentials-prod-v1
            items:
              - key: partner.token
                path: partner.token
              - key: partner.key-id
                path: partner.key-id
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: shop
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

Replace the placeholder image with your application image containing the integrated configuration and code snippets. Create the configuration sources first, then apply the workload.

The volumes reference resources in the same namespace as the Pod. The Secret and specified keys are not marked optional, so their absence prevents the container from starting as intended, rather than silently running with default credentials.

There is no Role or RoleBinding granting `get/list/watch` permissions on resources to the application in this sample. Kubelet and the platform mechanism prepare the volumes; reading files inside the container is not an API call made with the application's identity.

`automountServiceAccountToken: false` prevents automatic mounting of API credentials. [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#opt-out-of-api-credential-automounting)

Only apply that option when components genuinely do not need a token mounted via this mechanism. If workload identity or another component has its own identity requirement, evaluate that requirement. Business tokens in a Secret and credentials used to call the Kubernetes API are also not the same type of information.

That the application needs no API permissions to read Secrets does not mean Secrets need no protection. Permissions to create/modify workloads, container access permissions, and how data is mounted still determine who can use it. [Kubernetes Secret access](https://kubernetes.io/docs/concepts/configuration/secret/#information-security-for-secrets)

## 5. Profiles and Configuration Versions Are Two Coordinated Decisions

`SPRING_PROFILES_ACTIVE=prod` selects the profile in Spring. It does not automatically switch:

```yaml
volumes:
  - name: app-config
    configMap:
      name: orders-config-prod-v1
```

to another resource if you change the profile to `dev`.

In the volume model, the deployment tool chooses the ConfigMap/Secret for the environment, while Spring can select beans or file documents by profile:

| Decision layer | Example |
| --- | --- |
| Deployment environment | Manifest/overlay selects `orders-config-dev-v1` |
| Application profile | Env selects `dev` |
| Release version | Pod template references source set v1 or v2 |
| Data binding | Spring reads mounted files at the import paths |

If a volume contains both `application.yaml` and `application-prod.yaml`, Spring Boot can consider profile-specific variants during import. That is a selection among files already present on the filesystem, not a ConfigMap name lookup via the Kubernetes API.

Keep the convention simple so operators know which data is in use. You can use a single rendered file per environment as in the example, or a base file plus profile-specific files. Avoid creating many override layers while lacking visibility into the final resolved values.

## 6. Update and Rollback Procedures Are Part of the Architecture

### 6.1. Releasing a new configuration set

With the example's immutable resource model:

1. Create `orders-config-prod-v2` with marker `cfg-v2`.
2. If credentials also change, create `orders-credentials-prod-v2` with the corresponding public marker.
3. Verify the configuration set and credentials can be used together.
4. Update the required references in **a single Pod template update**.
5. Wait for new Pods to start, become Ready, and complete the rollout.
6. Verify the call path and markers on every Pod.
7. Retain old resources still needed for rollback per retention policy.

Changing just the ConfigMap reference is enough to alter the Pod template and trigger a rollout. There is no need to edit data in v1 or send refresh events to each Pod.

A single Pod template update can hold both references, yet creating multiple configuration resources is not an atomic Kubernetes transaction. Prepare the resources first so new Pods reference a ready set.

### 6.2. Accepting a period where two versions run concurrently

During a rolling update, the following may coexist:

```text
Old Pod: cfg-v1 + lab-key-v1
New Pod: cfg-v2 + lab-key-v2
```

`maxUnavailable: 0` helps keep Pods available during rollout, but makes no guarantee that configuration switches simultaneously across all replicas.

If a business change requires all instances to cut over to a new state at one exact instant, design a coordination protocol, data compatibility, or another control mechanism. Sending multiple refresh events also does not automatically create system-wide atomicity.

When rotating credentials, consider the partner authentication system and the overlap window where both sets are accepted. The rollout schedule only describes Pod lifecycles and does not control when credentials are revoked elsewhere.

### 6.3. Rollback must restore data, not just the image

When releasing with immutable resource names, reverting the Pod template to v1 references lets new Pods reuse v1 data, provided those resources still exist and external services still accept the corresponding credentials.

Conversely, if you keep a mutable ConfigMap with a fixed name and edit its contents in place, rolling back the image or Deployment revision does not automatically restore old ConfigMap contents.

A release record should link:

```text
image digest
+ ConfigMap reference
+ Secret reference or credential version
+ profile
+ observable marker
```

With this set of information, the decision to use volume-based configuration comes with a concrete traceability and recovery mechanism.

## 7. Pod Health and Call Path Reliability

### 7.1. Readiness supports backend selection

The Service selector must match Pod labels. Readiness indicates whether a Pod should receive traffic through the Service mechanism; liveness drives container restart decisions when the process state is no longer healthy.

The sample runs Actuator probes on the same port `8080` as the application. This avoids situations where a separate management port still reports healthy while the business listener is down.

Do not put inventory checks into orders' liveness probe just because orders calls inventory. A shared upstream outage should not cause every caller Pod to mass-restart. Including external dependencies in readiness must also consider the ability to serve remaining functionality. [Spring Boot Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes.external-state)

A health endpoint does not need DiscoveryClient or API permissions to read Pods just to reflect the application's internal state.

### 7.2. Removing an endpoint does not guarantee all old connections disappear

When a Pod stops or loses readiness, the system needs time to update new routes. Existing connections, in-flight requests, and how clients reconnect still play a role.

Therefore, the application needs:

- Timeouts matching the business budget.
- Shutdown behavior and grace period matching in-flight requests.
- Clear upstream error handling.
- Bounded retries if the operation and protocol allow them.

A Service does not decide on its own whether an order-creation command is safe to retry. When retrying write operations, idempotency mechanisms or corresponding business rules are required. This remains the application's responsibility whether backends are chosen by the platform or the client.

### 7.3. Platform dependencies still exist

Not putting a Kubernetes API client into the application shifts where responsibilities sit; it does not eliminate all cluster dependencies:

| Failing component | Impact to consider |
| --- | --- |
| DNS | New names or connections needing resolution may fail; existing connections/caches have their own behavior |
| Service dataplane or network path | Requests may time out or fail to reach backends even when DNS is correct |
| Kubernetes API/control plane | Pod creation, volume preparation, or status updates may be affected |
| Required ConfigMap/Secret source missing | New Pods may fail to start |
| One backend Pod stops | Callers must handle the update window and failed connections |
| All backends not Ready | A DNS address may still exist yet have no serving backends |

Do not write in the ADR that this model "operates completely independently of the API server". A more accurate description is that the application does not actively list/watch resources for the two functions under consideration; platform components still hold their own responsibilities.

## 8. Gathering Evidence to Conclude This Model Meets Requirements

The following commands are for an illustrative environment where the corresponding applications and resources are deployed; they are not pre-run output.

### 8.1. Verify the Service and backend path

```powershell
kubectl -n shop get service inventory-api -o yaml
kubectl -n shop get pods -l app=inventory-api -o wide
kubectl -n shop get endpointslices -l kubernetes.io/service-name=inventory-api -o yaml
kubectl -n shop rollout status deployment/orders-api --timeout=180s
```

Inspect selectors, Ready backend addresses, and ports. Do not merely check that the Service exists.

Open a path to the caller:

```powershell
kubectl -n shop port-forward service/orders-api 18080:80
```

In another terminal:

```powershell
$Config = Invoke-RestMethod -Uri 'http://localhost:18080/lab/config-version'
$Upstream = Invoke-RestMethod -Uri 'http://localhost:18080/lab/upstream'
$Config
$Upstream
```

Expected:

```text
configVersion: cfg-v1
credentialKeyId: lab-key-v1
upstream response component: inventory
upstream pod: an active inventory backend
```

A request to `/lab/upstream` makes orders call inventory from inside the cluster. This test differs from your laptop calling inventory directly over another tunnel.

If you need to isolate DNS issues, run name-resolution tools in a network context matching the caller Pod. For example, in a diagnostic container equipped with the necessary tools:

```sh
nslookup inventory-api.shop.svc.cluster.local
wget -qO- http://inventory-api.shop.svc.cluster.local:80/api/inventory/ping
```

Do not use DNS resolution results on your laptop to conclude that Pod DNS is working. If using a debug container, also account for network policies or proxies based on the actual request identity.

### 8.2. Replace backend Pods while keeping configuration addresses intact

In a lab with a multi-replica backend and an appropriate rollout process:

```powershell
kubectl -n shop rollout restart deployment/inventory-api
kubectl -n shop rollout status deployment/inventory-api --timeout=180s
```

Observe the `/lab/upstream` path before, during, and after the rollout. What must be demonstrated is that the caller continues using the same Service URL and stabilizes after the transition, without needing Pod IP updates in configuration.

Transient errors may occur depending on draining, connections, and designed retries. If the requirement is zero failed requests, verify that SLO under representative load and connection lifecycles; having only two replicas is not enough to infer that guarantee.

The returned Pod name can change after rollout. Do not require a fixed Pod sequence and do not require calls to alternate evenly across all backends.

### 8.3. Release configuration v2 and reconcile per caller

After creating v2 sources and updating references:

```powershell
kubectl -n shop rollout status deployment/orders-api --timeout=180s
kubectl -n shop get pods -l app=orders-api -o wide
kubectl -n shop get deployment orders-api -o yaml
```

Inspect the references in the Pod template and markers on each new Pod. Port-forwarding to a Service typically targets one Pod; to inspect each replica, select individual Pod names and open separate tunnels.

Results should correlate:

```text
Pod UID / image / ConfigMap ref / Secret ref / configVersion / credentialKeyId
```

Close tunnels attached to old Pods after rollout and reopen to the target Pod to inspect. A 200 response from an old Pod does not prove the new revision is running.

Also verify that the application truly needs no list/watch permissions for these functions: the build carries no component querying the API itself, manifests grant no resource read permissions just to load files, and the call path works with API credentials not automounted.

## 9. Signals That Additional Capabilities Are Needed

### 9.1. When to consider DiscoveryClient?

Consider application-side discovery if the consumer genuinely needs an instance list or metadata to perform a defined behavior. For example, a feature needs to select a group of instances by a controlled attribute and cannot be reasonably expressed with existing Services.

Spring Cloud Kubernetes DiscoveryClient provides instance data and metadata, with client options and namespace scoping. Using it brings the need to manage discovery data, read permissions, or a corresponding intermediary service. [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html)

Before adding it, clearly describe:

- Which metadata drives the behavior?
- How fresh must the data be?
- Who is responsible for handling disappearing or unready instances?
- Which namespace scope and permissions are required?
- How will you verify the final call path still uses the right port and scheme?

Simply needing to call into another namespace does not by itself create a requirement to read the Kubernetes API; namespace-qualified DNS names and appropriate network policies can fulfill it. Multi-cluster also requires solving cross-cluster connectivity and addressing; adding a DiscoveryClient does not create that network path.

### 9.2. When to consider Spring Cloud LoadBalancer?

Consider it when the application needs a client-side target selection policy that the current Service path does not satisfy, and you have determined which layer should own that policy.

In Spring Cloud Kubernetes 3.3, `POD` mode uses DiscoveryClient data; `SERVICE` mode goes through the Service address and has its own Service port selection rules. The two modes are not synonymous and do not share every port-selection property. [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html)

If the requirement is splitting traffic between two explicit versions, two Services with separate selectors may be an option. If the platform already provides a suitable routing mechanism, assess what is missing in the application before adding another decision layer.

Cases where two layers both select targets must be clearly documented. Operators must know where version, backend, and retries are decided to explain observed results.

### 9.3. When to consider Configuration Watcher?

Consider it when in-place configuration change requirements exceed what rollout can meet and the application can reload safely.

You must solve the change source, notification, reading new data, and consuming components together. Configuration Watcher can send refresh notifications, yet it does not automatically make every singleton or connection pool hot-reloadable.

Questions that must have answers:

| Question | Why it must be defined |
| --- | --- |
| Which configurations are allowed to hot-reload? | Some changes require reinitializing resources or data compatibility |
| What is the effective deadline? | Propagation and processing time must meet the requirement |
| Are temporarily mismatched replica versions acceptable? | Notification fan-out does not create a simultaneous transaction |
| Use HTTP or a bus for notifications? | Network paths, call permissions, and operational components differ |
| How are failures on a Pod detected? | Successful event delivery does not prove behavior changed |
| Is there recovery when new config is invalid? | Must avoid continuing to distribute a faulty change |

If update requirements remain satisfied by a verified rollout, you can continue keeping that mechanism.

### 9.4. Selection table by requirement

| Requirement | Appropriate first evaluation step |
| --- | --- |
| Call a known backend in the cluster | Service DNS and HTTP client |
| Environment-specific config loaded at startup | Volumes, file imports, and manifest source selection |
| Release-based config updates with rollback | Versioned sources and Pod template references |
| Need instance list, labels, or metadata | DiscoveryClient or a controlled data-delivery mechanism |
| Need client-side target selection control | Client/loadbalancer policy and its input data |
| Need header- or version-based routing | Evaluate platform routing capabilities and decision ownership |
| Need hot updates on running Pods | Re-readable sources, supported beans, and notification mechanism |
| Need individual member awareness with headless Service | Resolver behavior and protocol library |
| Want to observe Pod health | Probes, metrics, and observability tools; check whether the app truly needs the API |

This table is a starting point for analysis. The mere appearance of a keyword does not mean installing a specific starter.

## 10. Recording the Decision in an ADR with Revisit Criteria

A useful ADR states the target behavior, layer responsibilities, consequences, and evidence. The following template applies to this lesson's assumed context.

### ADR: Using Service DNS and volume-based configuration for orders-api

**Status:** Accepted for the current phase, after deployment-environment verification checks pass.

**Context:** Orders calls inventory through a known business endpoint. The backend lives in the cluster with its own Service and appropriate readiness. New configuration is permitted to take effect via rollout. The application does not yet require Pod selection by metadata or in-place bean updates.

**Decision:** Orders calls `inventory-api.shop.svc.<cluster-domain>:80` using a standard HTTP client. ConfigMap YAML and Secrets are mounted as volumes and imported via Spring Boot Config Data. Each release references versioned sources; sensitive data is never returned via observation endpoints.

**Platform responsibilities:** Maintain DNS, Services, and backend endpoints; provision volumes; execute Pod lifecycles according to manifests and probes.

**Application responsibilities:** Configure proper URLs, protocols, and timeouts; handle errors per the business contract; read/validate data at startup; support graceful shutdown; expose required config markers and health.

**Accepted consequences:** Configuration changes when new Pods start. During rollouts, multiple versions may coexist. Load distribution still depends on connections and network mechanisms; there is no per-request round-robin guarantee from this decision.

**Access permissions:** Calling Services and reading volumes do not require the application to list/watch Kubernetes resources. Do not automount API credentials for the illustrative workload. Permissions to create/modify workloads and Secrets remain controlled by the deployment authorization system.

**Evidence before broad rollout:** The business path via Service works; replacing backend Pods requires no URL change; each caller's configuration version matches its reference; rollout/rollback is observable; error behavior fits the defined budget.

**Conditions to revisit the decision:**

- A requirement arises to use instance metadata for target selection that current Service structures cannot satisfy.
- In-place configuration updates are needed within a time limit rollouts cannot meet.
- Measurements show the current connection/distribution mechanism violates requirements and reasonable tuning does not resolve it.
- The protocol or connection model shifts to requiring individual member awareness.
- Requirements for synchronizing configuration, credentials, or cross-cluster operations change.

**Evolution path:** Add each capability for the newly emerged requirement and re-measure behavior. Keep markers, URL/port contracts, and responsibilities clear so verification can occur before and after changes.

Do not write "Service/DNS is always enough" in the ADR. The decision holds within the recorded context and requirement set; the revisit criteria are precisely what keep it useful as the system evolves.

## 11. Criteria to Finalize the Current Choice

This lesson's model can be accepted when the deployment team has evidence for the following points:

1. Consumers call the correct Service, namespace, Service port, and protocol.
2. The system does not need a Pod list or metadata to perform the behavior under consideration.
3. Files are mounted properly, required data is validated, and markers are observable.
4. New configuration is received via rollout within the required deadline.
5. Multi-version transition windows and rollback are designed alongside the credential lifecycle.
6. Readiness, timeouts, shutdown, and connection errors are verified under representative load.
7. API permissions, client components, and operational controllers match actual needs.
8. Clear ownership and explicit criteria exist to revisit the decision.

A good decision clearly explains both the request path and configuration data flow. When Services, DNS, and volumes meet these criteria, a Spring application can rely on them while retaining the ability to add the exact Spring Cloud Kubernetes feature needed when deployment requirements change.
