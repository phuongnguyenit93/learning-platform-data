# Creating a Minimal Project and Verifying Initial Connectivity

## 1. Objective

A Spring Cloud Kubernetes project should start with a small, verifiable path:

1. The Spring application starts up cleanly.
2. The application exposes an HTTP endpoint and a health endpoint.
3. A Kubernetes Service provides a stable access name.
4. A client inside the cluster calls the Service via DNS.
5. Learners can distinguish application, Service, DNS, and network failures.

Only after the baseline works should you decide whether `DiscoveryClient`, ConfigMap, Secret, Spring Cloud LoadBalancer, or Configuration Watcher are needed. This keeps dependencies, manifests, and RBAC grounded in clear rationale.

Example using two workloads:

- `orders` provides an HTTP API;
- `checkout` calls `orders` by Service name.

~~~text
+-------------------+       http://orders:8080       +------------------+
| checkout Pod      | ----------------------------> | orders Service   |
| Spring HTTP client|                               | ClusterIP        |
+-------------------+                               +--------+---------+
                                                            |
                                                       EndpointSlice
                                                            |
                                                            v
                                                    +---------------+
                                                    | orders Pod    |
                                                    +---------------+
~~~

DNS resolves the Service name; the Service routes connections to ready Pods. `checkout` does not need to list Pods to send requests.

## 2. Keeping Initial Dependency Scope Small

| Capability | Component to Consider | Required at Initial Step? |
| --- | --- | --- |
| HTTP server | Spring Web or equivalent starter | Yes |
| Health endpoint | Spring Boot Actuator | Recommended |
| HTTP client | RestClient, WebClient, or equivalent client | Yes for checkout |
| Call Service via DNS | Kubernetes DNS and HTTP client | Yes |
| Discovery via Kubernetes API | Spring Cloud Kubernetes Discovery | Not yet |
| Read ConfigMap/Secret via API | Spring Cloud Kubernetes Config | Not yet |
| Client-side load balancing | Spring Cloud LoadBalancer | Not yet |
| Watch runtime configuration | Watcher or reload integration | Not yet |

Starter names and versions must align with the Spring Boot, Spring Cloud, and Spring Cloud Kubernetes lines managed by your project. Never copy random versions across release trains.

If `checkout` only calls `http://orders:8080`, adding discovery increases dependencies, configuration, and RBAC permissions without delivering corresponding value. Kubernetes Services and DNS already solve addressing.

## 3. Creating the `orders` Application

### 3.1. Main Class and Controller

Minimal logical structure:

~~~text
orders/
  src/main/java/.../OrdersApplication.java
  src/main/java/.../OrdersController.java
  src/main/resources/application.yml
~~~

Main application class:

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

Controller used to test connectivity:

~~~java
package com.example.orders;

import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrdersController {

    @GetMapping("/orders/{id}")
    Map<String, Object> findOrder(@PathVariable String id) {
        return Map.of(
                "id", id,
                "status", "CONFIRMED",
                "source", "orders");
    }
}
~~~

This endpoint is purely a verification point. A real application requires DTOs, validation, authentication, and error handling according to its API contract.

### 3.2. Port and Health Endpoint

~~~yaml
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
~~~

When using Actuator readiness and liveness, verify that the endpoints are actually exposed and not blocked by security configuration. If the management server listens on a separate port, declare the right port in both the container and probes.

Declaring `containerPort` does not automatically make a process listen on that port. The Spring application must still bind to the matching `server.port` or management port.

## 4. Creating the `checkout` Application

### 4.1. URL Configuration

`checkout` receives the `orders` URL from a property:

~~~yaml
orders:
  base-url: http://orders:8080
~~~

In manifests, you can map the `ORDERS_BASE_URL` environment variable to this property following Spring Boot binding rules. Never hardcode Pod IPs in configuration because IPs change on rollouts, rescheduling, or scaling. The Service name is the stable address.

### 4.2. Type-Safe Configuration and HTTP Client

Use Configuration Properties to avoid coupling to raw placeholders:

~~~java
package com.example.checkout;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders")
public record OrdersProperties(String baseUrl) {
}
~~~

Register this record using your project's configuration properties enablement mechanism. Create the `RestClient`:

~~~java
package com.example.checkout;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class OrdersClientConfiguration {

    @Bean
    RestClient ordersRestClient(
            RestClient.Builder builder,
            OrdersProperties properties) {
        return builder.baseUrl(properties.baseUrl()).build();
    }
}
~~~

Gateway calling `orders`:

~~~java
package com.example.checkout;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class OrdersGateway {

    private final RestClient client;

    public OrdersGateway(
            @Qualifier("ordersRestClient") RestClient client) {
        this.client = client;
    }

    public String findOrder(String id) {
        return client.get()
                .uri("/orders/{id}", id)
                .retrieve()
                .body(String.class);
    }
}
~~~

Controller to test `checkout` externally:

~~~java
package com.example.checkout;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CheckoutController {

    private final OrdersGateway ordersGateway;

    public CheckoutController(OrdersGateway ordersGateway) {
        this.ordersGateway = ordersGateway;
    }

    @GetMapping("/checkout/orders/{id}")
    String order(@PathVariable String id) {
        return ordersGateway.findOrder(id);
    }
}
~~~

This example does not use a service ID through LoadBalancer. The host `orders` is resolved as a standard hostname by DNS inside the Pod.

A production client needs connect timeouts, read timeouts, business time budgets, status code handling, and conditional retries. Retrying write operations can cause duplicates if the API is not idempotent.

## 5. Manifests for `orders`

### 5.1. Deployment

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: shop
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: orders
          image: registry.example.com/orders:1.0.0
          ports:
            - name: http
              containerPort: 8080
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
~~~

The image is a placeholder and must be replaced with a real image. Readiness prevents the Service from sending traffic to an unready Pod. Liveness should only check states that a restart can recover from. If the app takes a long time to start, consider `startupProbe` instead of making liveness overly aggressive.

### 5.2. Service

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

Relationships to verify:

- The Service selector `app: orders` must match the Pod template labels.
- `port: 8080` is the port clients call on the Service.
- `targetPort: http` references the container port named `http`.
- The Service name `orders` creates the DNS entry in the namespace.
- An unready Pod must not serve as a ready backend for normal traffic.

A mismatched selector can allow DNS to resolve while the Service has zero endpoints.

## 6. Manifests for `checkout`

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: shop
spec:
  replicas: 1
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: ORDERS_BASE_URL
              value: http://orders:8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
~~~

If `checkout` needs to be called by another client inside the cluster:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: checkout
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

Clients in the `shop` namespace can call `http://checkout:8080`. Clients in other namespaces can use the namespace-qualified name if DNS and NetworkPolicy permit it.

## 7. Verifying Each Layer

The commands below are examples for operators with appropriate permissions. This lesson does not execute these commands.

### 7.1. Checking Pods, Service, and Endpoints

~~~bash
kubectl -n shop get pods -l app=orders
kubectl -n shop get service orders
kubectl -n shop get endpointslices -l kubernetes.io/service-name=orders
~~~

Check:

- Is the Pod `Running` and `Ready`?
- Does the Service selector match the labels?
- Does the EndpointSlice contain backend addresses?
- Does the endpoint port match `targetPort`?

If a Pod is `Running` yet not `Ready`, the endpoint set may be empty or exclude that Pod from traffic.

### 7.2. Checking DNS from `checkout`

If the image includes `nslookup`:

~~~bash
kubectl -n shop exec deploy/checkout -- nslookup orders
~~~

Test from inside the `checkout` Pod's context; DNS results on a laptop do not represent in-cluster DNS. Minimal images may lack `nslookup`; in that case, use an appropriate debug utility or dedicated diagnostic Pod.

### 7.3. Checking HTTP

If the container includes `curl`:

~~~bash
kubectl -n shop exec deploy/checkout -- curl --connect-timeout 2 --max-time 5 http://orders:8080/orders/123
~~~

An HTTP `404` because an order doesn't exist still proves the request reached the application. That differs completely from DNS failures, timeouts, or connection refused.

Test `checkout`'s gateway:

~~~bash
kubectl -n shop exec deploy/checkout -- curl --connect-timeout 2 --max-time 5 http://localhost:8080/checkout/orders/123
~~~

Then cross-check `orders` logs to confirm the downstream request arrived.

## 8. Classifying Initial Connectivity Errors

| Symptom | Possible Meaning | First Check |
| --- | --- | --- |
| Cannot resolve `orders` | Wrong name, namespace, or DNS | Service name, namespace, DNS policy |
| DNS resolves yet request times out | Network, policy, endpoints, or backend | EndpointSlice, NetworkPolicy, readiness |
| Connection refused | Wrong port or no listening process | `targetPort`, `server.port`, and logs |
| HTTP `404` from `orders` | Request reached server yet path or data is wrong | Controller mapping and ID |
| HTTP `401`/`403` | API requires authentication | Tokens, credentials, and security config |
| HTTP `5xx` | Target app or downstream dependency failed | Logs, health, and traces |
| `checkout` fails before downstream call | Property binding or gateway error | `orders.base-url` and exception |
| Intermittent failures | Inconsistent replicas or ongoing rollout | Image, config, and readiness per Pod |

Do not tweak RBAC when the failure is just a wrong port. RBAC governs the Kubernetes API; it will not fix HTTP clients or DNS.

## 9. When to Add Spring Cloud Kubernetes?

### DiscoveryClient

Add when the application needs to list services, inspect instances and metadata, or use a unified discovery abstraction across environments. If discovery relies on the Kubernetes API, configure a ServiceAccount and proper resource permissions. Never grant cluster-wide permissions just to call one Service.

### Config Integration

Add when the application needs to read ConfigMaps or Secrets directly via the integration instead of injecting environment variables or volumes. Decide whether configuration loads at startup or runtime, how invalid config is handled, and whether Secrets could appear in logs or Actuator.

### Spring Cloud LoadBalancer

Add when the client must select instances using its own policy. Know whether the instance source returns Pod addresses, Service addresses, gateways, or cached lists. If calling a single stable ClusterIP, LoadBalancer may be redundant overhead.

### Configuration Watcher

Add when configuration changes must take effect inside already-running processes. Design validation, refresh, reconnects, rollback, and behavior when the watcher disconnects. If rollouts are an acceptable update path, a watcher may not be necessary.

## 10. ConfigMap, Secret, and RBAC

ConfigMaps suit non-sensitive data:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-settings
  namespace: shop
data:
  ORDERS_BASE_URL: http://orders:8080
  CHECKOUT_TIMEOUT_MS: "800"
~~~

You can inject them via `envFrom` or individual keys. A running process's environment does not update automatically when a ConfigMap changes; a rollout or reload mechanism is needed.

Secrets are for credentials or tokens:

~~~yaml
env:
  - name: ORDERS_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: orders-client
        key: token
~~~

Never bake Secrets into images, logs, or Actuator endpoints. Plan for rotation; new values do not automatically change inside a running process without a reload mechanism or rollout.

If `checkout` only calls `http://orders:8080`, it does not need to read Services or Pods via the Kubernetes API to send HTTP requests. You can withhold `list/watch` Pod permissions from `checkout`'s ServiceAccount. Only when enabling API-backed discovery, config integration, or a watcher is corresponding RBAC required.

RBAC and NetworkPolicy are two distinct layers: having permission to read a Service does not guarantee TCP reachability to the backend; having network reachability does not grant permission to read resources via the API.

## 11. Testing with Multiple Replicas

Once the single-replica baseline works, scale `orders` to three replicas:

~~~yaml
spec:
  replicas: 3
~~~

Keep `checkout`'s URL unchanged and observe:

- the Service name stays unchanged;
- Pod IPs can change;
- EndpointSlices update according to readiness;
- rollouts keep unready Pods out of normal traffic;
- requests may distribute unevenly due to connection pooling and keep-alive.

Do not expect every individual request to split evenly in strict proportion. Services balance at the connection/dataplane level; HTTP clients may reuse persistent connections.

## 12. Minimal Project Checklist

- `orders` starts cleanly and its health endpoint works.
- Deployment labels match the Service selector.
- Probes point to the exact path, port, and scheme.
- The Service defines the right `port` and `targetPort`.
- `checkout` receives the right `orders` base URL.
- DNS resolution is verified from inside the `checkout` Pod.
- DNS, connection, and HTTP status failures are cleanly distinguished.
- HTTP clients configure appropriate timeouts and retries.
- ConfigMaps and Secrets have clear update policies.
- The DNS call path carries no unnecessary RBAC permissions.
- Discovery, config, load balancing, or watcher are added only for specific needs.

A checklist creates a repeatable baseline. When adding a new integration breaks that baseline, the diagnostic scope stays small.

## 13. Conclusion

A minimal Spring Cloud Kubernetes project should begin with HTTP endpoints, health endpoints, a Deployment, a Service, and a client calling the Service via DNS. This path verifies the Kubernetes foundation before enabling every integration.

`DiscoveryClient` serves needs for service or instance metadata. ConfigMaps and Secrets can flow through environment variables or volumes when startup configuration suffices; Config integration and Configuration Watcher address concrete runtime reading or refresh needs. Spring Cloud LoadBalancer is only required when the client must select instances using a custom policy.

Starting small, verifying layer by layer, and keeping RBAC minimal make Spring Cloud Kubernetes adoption easier to explain, diagnose, and extend.
