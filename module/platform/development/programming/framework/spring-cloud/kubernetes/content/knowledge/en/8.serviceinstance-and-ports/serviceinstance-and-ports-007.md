# Exposing labels, annotations, and resource info in metadata

> Chapter: ServiceInstance and Ports — Module: SPRING_CLOUD_KUBERNETES.

A `ServiceInstance` identifies a service target through properties such as service name, host, port, and URI. When you need to know which group a backend belongs to, which namespace the Service resides in, or which build revision a Pod runs, address properties alone are not enough. Metadata adds context so applications can observe, classify, and enforce explicitly designed policies.

In Spring Cloud Kubernetes, this data can come from Service labels and annotations, port information, namespace, Service type, or metadata from the Pod backing the endpoint. What matters is preserving the exact source and scope of each field rather than collapsing all Kubernetes details into an undifferentiated map.

This lesson focuses on configuring and reading metadata in `DiscoveryClient`. Spring Cloud LoadBalancer only uses the keys understood by its configured policies. ConfigMap, Secret, and Configuration Watcher serve configuration management; you do not need to add them merely to expose Service labels in discovery results.

## 1. Distinguishing three metadata layers

The word "metadata" appears in both Kubernetes and Spring, yet it does not refer to the same structure.

| Data Layer | Example | Scope |
| --- | --- | --- |
| Kubernetes object `metadata` | `name`, `namespace`, `uid`, `labels`, `annotations` on a Service | A single specific API object |
| `ServiceInstance.getMetadata()` | `Map<String, String>` | Spring's view of an instance, which may hold data mapped from multiple sources |
| Extended Pod metadata | Map of labels and annotations of the associated Pod | Per backend, depending on implementation and discovery options |

Not every field of Kubernetes `ObjectMeta` is automatically copied into `ServiceInstance.getMetadata()`. Conversely, a key in Spring's map may be a synthesized key produced by the library rather than an original label on the Service.

A proper reading always answers four questions: where the value originates, whether it belongs to the Service or the Pod, whether it is mapped automatically, and which component consumes it.

## 2. Choosing labels and annotations by meaning

Labels are suited for organizing, classifying, and selecting resources. Annotations are suited for descriptive supplementary information, such as runbook links or operational notes. Both are string-to-string maps, though label values follow stricter syntax rules. See [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) and [Annotations](https://kubernetes.io/docs/concepts/overview/working-with-objects/annotations/).

Example `inventory` Service in the `shop` namespace:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory
  namespace: shop
  labels:
    app.kubernetes.io/name: inventory
    learning.example.com/tier: backend
    learning.example.com/owner: catalog-team
  annotations:
    learning.example.com/owner: "Product Catalog Team"
    learning.example.com/runbook: "https://ops.example.com/runbooks/inventory"
    learning.example.com/build-revision: "svc-definition-v1"
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: inventory
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
    - name: management
      protocol: TCP
      port: 9090
      targetPort: management
```

In this example, the backend Pods are assumed to declare ports `http:8080` and `management:9090` and carry labels matching the selector. The manifest above describes the Service; it does not create Pods or the backend application.

Notice that the key `learning.example.com/owner` appears in both labels and annotations with two different values. Kubernetes allows this because they live in two separate maps. When projecting into a flat Spring map, distinguish their sources to avoid overwriting values.

Values that look numeric or boolean should still be written as strings when placed in labels or annotations:

```yaml
metadata:
  labels:
    learning.example.com/generation: "7"
  annotations:
    learning.example.com/audit-enabled: "true"
```

Annotations can hold long text or JSON, yet an application reading metadata still receives strings. Only parse structured content when there is an explicit data contract, size limit, and error-handling strategy.

## 3. Enabling mapping and setting clear prefixes

Example configuration for a Spring application running in the cluster using Kubernetes `DiscoveryClient`:

```yaml
spring:
  application:
    name: order-service
  cloud:
    kubernetes:
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - shop
        use-endpoint-slices: true
        primary-port-name: http
        metadata:
          add-labels: true
          labels-prefix: "svc.label."
          add-annotations: true
          annotations-prefix: "svc.annotation."
          add-ports: true
          ports-prefix: "port."
          add-pod-labels: false
          add-pod-annotations: false
```

This is configuration on the application reading discovery, not an annotation to add to the Service. Use compatible Spring Boot, Spring Cloud, and Spring Cloud Kubernetes versions managed by your project; cross-check properties against the documentation branch for your exact version.

| Property under `spring.cloud.kubernetes.discovery.metadata` | Function |
| --- | --- |
| `add-labels` | Includes Service labels in the returned metadata |
| `labels-prefix` | Prepends a prefix to label keys when exporting to the map |
| `add-annotations` | Includes Service annotations in the returned metadata |
| `annotations-prefix` | Prepends a prefix to annotation keys when exporting to the map |
| `add-ports` | Adds port information to metadata |
| `ports-prefix` | Sets the prefix for port keys |
| `add-pod-labels` | Requests adding labels of the associated Pod if the implementation can retrieve them |
| `add-pod-annotations` | Requests adding annotations of the associated Pod |

Option names and defaults are published in [Common application properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html). The example spells out explicit values so readers do not have to guess defaults.

A prefix is a string prepended to the original key. Include the trailing dot yourself if that is your convention. With the configuration above:

```text
learning.example.com/owner from label
    -> svc.label.learning.example.com/owner

learning.example.com/owner from annotation
    -> svc.annotation.learning.example.com/owner
```

The `/` in a Kubernetes key remains part of the map key. It does not turn into nested properties or dots automatically.

Using distinct prefixes also prevents colliding application keys with synthesized keys such as `k8s_namespace` and `type`. Never rely on overwrite order when two sources emit the same key.

## 4. Reading results and understanding built-in resource metadata

With the Service from section 2, a backend exposing the two assumed ports, and the configuration from section 3, an illustrative metadata snippet is:

```json
{
  "svc.label.app.kubernetes.io/name": "inventory",
  "svc.label.learning.example.com/tier": "backend",
  "svc.label.learning.example.com/owner": "catalog-team",
  "svc.annotation.learning.example.com/owner": "Product Catalog Team",
  "svc.annotation.learning.example.com/runbook": "https://ops.example.com/runbooks/inventory",
  "svc.annotation.learning.example.com/build-revision": "svc-definition-v1",
  "port.http": "8080",
  "port.management": "9090",
  "k8s_namespace": "shop",
  "type": "ClusterIP"
}
```

This is expected data explaining how mapping works, not logs captured from a specific cluster. Key order in JSON carries no meaning.

Spring Cloud Kubernetes documents labels, annotations, port info, namespace keys, and Service type keys in [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

The following fields should not be confused:

| Data Needed | Where to Read First | What Not to Infer |
| --- | --- | --- |
| Service name | `instance.getServiceId()` | Do not assume an extra `metadata.name` key exists |
| Primary host and port | `instance.getHost()`, `instance.getPort()` | Secondary port keys do not replace the primary port |
| Namespace exported in map | `metadata.get("k8s_namespace")` | Do not infer namespace from an identically named label |
| Service type | `metadata.get("type")` | Do not equate `ClusterIP` with backend health |
| Service labels and annotations | Keys after prepending configured prefixes | Do not treat them as Pod-specific labels |
| Resource UID, resourceVersion | Source Kubernetes object, if actually needed | Do not assume matching keys exist in flat metadata |

`getMetadata()` returns `String` values. Thus, `"9090"` must be parsed if the application genuinely needs an integer. If you only want to call the selected primary port, calling `getPort()` directly is clearer.

In this example, the Service port and backend port are intentionally equal. When the two differ, check your discovery path and implementation version to know which port values are placed into the map. Never grab a secondary key and override `getPort()` arbitrarily.

`add-ports: true` does not make the client send requests to the management port automatically. Likewise, adding a `track: canary` label does not create canary traffic splitting by itself; a selection policy must explicitly read and interpret that metadata.

## 5. Reading metadata in a Spring application

This example uses Java 17 or later, Spring Web, and the Fabric8 discovery starter. These dependencies are placed in a Spring Boot project managed by a compatible BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8</artifactId>
</dependency>
```

The main application enables discovery and sits in the same parent package as the controller:

```java
package example.metadata;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;

@SpringBootApplication
@EnableDiscoveryClient
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
```

To inspect metadata, create a projection containing only the keys you need. Never mutate the map returned by the client directly: it may belong to cached data or be shared across components.

```java
package example.metadata;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class InventoryMetadataController {
    private static final Set<String> EXPORTED_KEYS = Set.of(
            "k8s_namespace",
            "type",
            "svc.label.learning.example.com/tier",
            "svc.label.learning.example.com/owner",
            "svc.annotation.learning.example.com/owner",
            "svc.annotation.learning.example.com/build-revision",
            "port.http",
            "port.management");

    private final DiscoveryClient discoveryClient;

    public InventoryMetadataController(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/internal/discovery/inventory/metadata")
    public List<InstanceMetadataView> inventory() {
        return discoveryClient.getInstances("inventory").stream()
                .map(this::toView)
                .toList();
    }

    private InstanceMetadataView toView(ServiceInstance instance) {
        return new InstanceMetadataView(
                instance.getServiceId(),
                instance.getInstanceId(),
                instance.getHost(),
                instance.getPort(),
                selected(instance.getMetadata(), EXPORTED_KEYS));
    }

    private static Map<String, String> selected(
            Map<String, String> source, Set<String> keys) {
        if (source == null || source.isEmpty()) {
            return Map.of();
        }

        Map<String, String> result = new HashMap<>();
        for (String key : keys) {
            String value = source.get(key);
            if (value != null) {
                result.put(key, value);
            }
        }
        return Map.copyOf(result);
    }

    public record InstanceMetadataView(
            String serviceId,
            String instanceId,
            String host,
            int port,
            Map<String, String> metadata) {
    }
}
```

The controller preserves empty-string values if they actually exist; it does not substitute a default value to mask missing keys. Missing keys can happen because mapping options are disabled, a different prefix is used, the source object lacks that data, or the implementation returns a different instance type.

The endpoint above is for internal observation; it does not test backend connectivity and does not enforce routing policies. In real environments, place it behind access controls because the response exposes addresses and operational metadata.

If you need to filter by owner, read the exact Service key under this configuration:

```java
boolean belongsToCatalogTeam = "catalog-team".equals(
        instance.getMetadata().get("svc.label.learning.example.com/owner"));
```

That is solely a classification expression. To use it for backend selection, design handling for zero candidates, missing keys, and changing data.
