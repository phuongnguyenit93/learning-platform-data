# Service and Selectors Matching the Right Pods

In the **Deployment Manifests** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson addresses a common issue: the Spring application is already running in a Pod, the Service already has a DNS name, yet requests still do not reach the right instance. The root cause may lie in a selector choosing the wrong set of Pods, an unsuitable target port, or a backend that is not ready.

A properly working Service is the foundation for both DNS-based access and features like DiscoveryClient and Spring Cloud LoadBalancer. ConfigMap, Secret, or Configuration Watcher cannot automatically fix a Service pointing to the wrong Pods. Therefore, you need to understand the relationships among labels, selectors, EndpointSlices, and listeners before adding Spring Cloud Kubernetes integration layers.

## 1. Objectives and scope

After this lesson, you will be able to:

- Compare a Service's selector against the actual labels on Pods.
- Distinguish a Deployment's selector from a Service's selector.
- Create Deployments and Services with stable identities across rollouts.
- Inspect namespace, EndpointSlice, readiness, and port mappings in a clear sequence.
- Distinguish DiscoveryClient's Service filters from the Kubernetes Pod selection mechanism.

The example uses a Spring Boot application with web starter and Actuator, serving HTTP on `8080`. The illustrative probe properties match the Spring Boot `3.5.x` line; the project needs to manage compatible Spring Cloud versions separately.

This lesson focuses on a **ClusterIP Service with a selector**, backed by regular Pods. Selectorless Services, ExternalName Services, and headless Services have their own usage models; do not extrapolate all DNS or routing conclusions from this example to those models.

The filenames, manifests, commands, and outputs below are examples for a practice environment. They do not imply that resources have already been created or commands have already been run in the module.

## 2. How does a Service select a set of Pods?

### 2.1. Label matching, not Deployment name matching

For a Service with a selector:

```yaml
spec:
  selector:
    app.kubernetes.io/name: orders
    app.kubernetes.io/instance: orders-main
    app.kubernetes.io/component: api
```

A Pod is selected when:

1. The Pod is in the same namespace as the Service.
2. The Pod has all three labels above.
3. Each label's value matches exactly.

This can be expressed as the condition:

```text
Pod.namespace = Service.namespace
AND Pod.labels["app.kubernetes.io/name"] = "orders"
AND Pod.labels["app.kubernetes.io/instance"] = "orders-main"
AND Pod.labels["app.kubernetes.io/component"] = "api"
```

A Pod may carry additional labels such as version or deployment group; extra labels do not break the match if the selector does not require them.

A Service does not look up Pods by Deployment name, container name, image repository, or Spring application name. Using the same name across multiple resources is a readability convention, not an implicit link inferred by Kubernetes.

### 2.2. Conditions in a Service selector are ANDed

Three selector lines do not mean matching any single label. They must all be true simultaneously.

`Service.spec.selector` is an equality-based label map. Do not put `matchLabels`, `matchExpressions`, or expressions like `version in (v1,v2)` here as you would with some other selector types.

`kubectl get pods -l 'version in (v1,v2)'` may be a valid query, but that does not make `Service.spec.selector` support the same expression syntax. See [Kubernetes: Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

### 2.3. A small comparison table

Suppose the Service is in the `training` namespace, using the three-label selector above:

| Hypothetical Pod | Namespace | name | instance | component | Matches selector? |
| --- | --- | --- | --- | --- | --- |
| orders-a | training | orders | orders-main | api | Yes |
| orders-b | training | orders | orders-main | api | Yes, even with an extra new version label |
| orders-worker | training | orders | orders-main | worker | No: wrong component |
| orders-test | training | orders | orders-test | api | No: wrong instance |
| orders-prod | production | orders | orders-main | api | No: different namespace |
| orders-not-ready | training | orders | orders-main | api | Yes; readiness is a separate evaluation step |

In the table, `name`, `instance`, and `component` are shorthand for the three `app.kubernetes.io/...` keys. They are not the Pod's `metadata.name` field.

## 3. Placing labels in the right locations in Deployment and Service

There are three easily confused places:

| Location | Which object does the label describe? | Does it directly make a Service select a Pod? |
| --- | --- | --- |
| `Deployment.metadata.labels` | The Deployment object | No |
| `Deployment.spec.template.metadata.labels` | Pods created from the template | Yes, when created Pods carry those labels |
| `Service.metadata.labels` | The Service object | No; may be used by discovery or monitoring tools to filter Services |

Declaring a label in `Deployment.metadata.labels` does not automatically copy that label onto Pods. Similarly, adding `app: orders` to a Service's metadata is not equivalent to adding a condition to `Service.spec.selector`.

In addition, a Deployment has its own selector:

```text
Deployment.spec.selector
    -> identifies the set of Pods managed by the controller

Service.spec.selector
    -> identifies the set of Pods used as the Service's backends
```

With an `apps/v1` Deployment, the selector must match the labels in the Pod template and cannot be changed after the Deployment is created. A Service's selector can be updated, though changing it alters the backend set serving traffic. These are two types of changes with different impacts. See [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

A Service can serve Pods from multiple workloads if the labels match. It does not need an owner reference to a specific Deployment. Conversely, you should not design independent controllers with overlapping management selectors; a Service intentionally selecting multiple Pod groups does not mean those groups' controllers should share the same selector.

## 4. End-to-end manifest example

### 4.1. Preparing the application

Example application:

- Spring name: `orders-service`.
- Deployment: `orders-api`.
- Service: `orders-service`.
- Namespace: `training`.
- Application port: `8080`.
- Service port: `80`.
- Pods belong to the `orders-main` instance and `api` component.

Minimal configuration for the practice application:

```yaml
spring:
  application:
    name: orders-service

server:
  port: 8080
  address: 0.0.0.0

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

The application needs Actuator and must allow kubelet to read the proper health paths. If Spring Security is present, appropriate probe rules must be integrated. Here the business port and Actuator share the same port to focus on the Service–Pod relationship.

### 4.2. Deployment

Replace `IMAGE_REF` with an actual verified image. The `training` namespace and image pull permissions must exist before deploying.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: training
  labels:
    app.kubernetes.io/name: orders
    app.kubernetes.io/instance: orders-main
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: orders
      app.kubernetes.io/instance: orders-main
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders
        app.kubernetes.io/instance: orders-main
        app.kubernetes.io/component: api
        app.kubernetes.io/version: "1.0.0"
        track: stable
    spec:
      containers:
        - name: orders
          image: IMAGE_REF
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
            - name: APP_VERSION
              value: "1.0.0"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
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
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

Resource and probe values are practice starting points and must be adjusted based on measurements. The version label and `APP_VERSION` pair only help identify the deployed version; the release source must keep them aligned with the actual image.

The Deployment's selector does not include `version` or `pod-template-hash`. This allows the controller to replace Pods with new versions while maintaining a stable identity.

### 4.3. Service

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-service
  namespace: training
  labels:
    app.kubernetes.io/name: orders
    purpose: business
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders
    app.kubernetes.io/instance: orders-main
    app.kubernetes.io/component: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

All three conditions in the Service selector appear in the Pod template. Having the Deployment named `orders-api` causes no issues: the selector does not require the Deployment name to equal the Service name.

The `purpose: business` label sits on the Service to classify the Service. It is not a Pod selection condition because it is not inside `spec.selector`.

### 4.4. An instance-identification endpoint for the practice lab

To know which Pod a request reaches, you can add the following controller to a package scanned by the application:

```java
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class InstanceController {

    @GetMapping("/api/instance")
    public Map<String, String> instance() {
        Map<String, String> env = System.getenv();
        return Map.of(
                "pod", env.getOrDefault("POD_NAME", "local"),
                "namespace", env.getOrDefault("POD_NAMESPACE", "local"),
                "version", env.getOrDefault("APP_VERSION", "unknown")
        );
    }
}
```

The data above is read from environment variables declared in the manifest; the endpoint does not need permission to read Pods via the Kubernetes API. It helps observe the practice lab, and infrastructure information should not be arbitrarily exposed externally without considering the application's access controls.

## 5. Matching Pods is not enough: ports must map properly

Path of the example:

```mermaid
flowchart LR
    C[Client in cluster] --> D[DNS orders-service]
    D --> S[ClusterIP port 80]
    S --> E[Eligible backend set]
    E --> P1[Pod A port 8080]
    E --> P2[Pod B port 8080]
    L[Service selector] --> E
    R[Readiness and endpoint status] --> E
```

The fields have distinct meanings:

| Field | In the example | Role |
| --- | --- | --- |
| `Service.spec.ports[].port` | `80` | Port that clients call on the Service |
| `Service.spec.ports[].targetPort` | `http` | Port name to resolve on selected Pods |
| `container.ports[].name` | `http` | Port name on the Pod side |
| `container.ports[].containerPort` | `8080` | Port number corresponding to that name |
| Spring `server.port` | `8080` | Actual listener of the application |

A client in the same namespace can call:

```text
http://orders-service/api/instance
```

HTTP defaults to port `80`. A client in another namespace can use a namespaced name such as `orders-service.training`; DNS resolving the Service does not make that Service's selector pick Pods in the client's namespace.

Declaring `containerPort: 8080` does not open a socket automatically. Spring must still listen on that port and accept connections via the Pod IP rather than binding only to loopback.

### 5.1. Named targetPort enables controlled changes

Suppose during a rollout, old Pods define `http=8080`, new Pods define `http=9090`, and the new application actually listens on `9090`. A Service keeping `targetPort: http` can map to the appropriate port number for each Pod.

The condition is that the name, protocol, probes, and listener configuration of each version are all accurate. If a fixed numeric `targetPort: 8080` is used, new Pods listening only on `9090` will not be served properly through that configuration.

For numeric ports, use a YAML number; do not use the string `"8080"` to represent a numeric port. `targetPort` supports both numbers and names, so data type matters.

A Service can map a client port different from the Pod port and supports named targetPort. See [Kubernetes: Service](https://kubernetes.io/docs/concepts/services-networking/service/).

### 5.2. Avoid picking the management port for business requests

If the application also opens Actuator on `8081`, the business Service must still point to the business port. The right Pod with the wrong port can return `404`, `401`, or Actuator responses instead of the API output.

When a Service has multiple ports, name them clearly and verify the port selection configuration of any discovery or LoadBalancer component. A correct selector does not decide for those components which port they should call.

## 6. What do EndpointSlice and readiness tell us?

### 6.1. From selector to backend

For a Service with a selector, the control plane watches the matching Pod set and maintains the associated EndpointSlices. The chain of relationships looks like this:

```text
Service selector
    -> Pods with matching labels in the same namespace
    -> backend addresses and ports in EndpointSlice
    -> endpoint status and routing rules
    -> connection to the application's listener
```

A Service can have multiple EndpointSlices. Do not just open the first slice and conclude you have checked every backend. A named targetPort resolving to different port numbers or multiple address families can also place backends in different slices.

An illustrative excerpt of data generated by the controller:

```yaml
metadata:
  labels:
    kubernetes.io/service-name: orders-service
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - 10.244.2.7
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      namespace: training
      name: orders-api-example-a
```

This is illustrative data for reading, not an EndpointSlice manifest to manually apply for a controller-managed Service.

### 6.2. Three concepts to distinguish when investigating

| Observation | Conclusion that can be drawn | What is not yet proven |
| --- | --- | --- |
| Pod matches labels | The Pod belongs to the targeted selector set | The Pod is ready or has the right listener |
| Endpoint appears | An address is published in backend data | The endpoint is currently used for normal traffic |
| Endpoint is ready | Eligible to receive traffic under the normal model | NetworkPolicy, TLS, HTTP permissions, and business logic are all correct |

For a normal Service without `publishNotReadyAddresses` enabled, unready Pods are not selected for normal traffic as ready backends. The endpoint may still appear with a not-ready status.

Do not equate `Running` with `Ready`. A container may remain running while readiness has not yet succeeded. For terminating Pods, also inspect `serving` and `terminating` during investigation; do not infer every case from an IP address alone.

Do not use `publishNotReadyAddresses: true` as a quick fix for readiness or selector errors. This option changes how endpoint status is published and has its own specific purpose. See [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

### 6.3. DNS success does not prove backends are working

With the ClusterIP Service in the example, the DNS name can still resolve even when no ready backend exists. Therefore, a successful `nslookup` only resolves part of the path.

Conversely, a Service with valid backends but broken client DNS can still cause requests to fail before traffic reaches the Service. Classify the right layer instead of restarting the entire application whenever you see a timeout.

## 7. Verifying with the exact declared selector

### 7.1. Reading the actual Service and Pods

In the practice environment, start with:

```shell
kubectl -n training get service orders-service -o yaml
kubectl -n training get deployment orders-api -o yaml
kubectl -n training get pods --show-labels
```

Do not just read the source manifests. Helm, Kustomize, admission controllers, or another update may make the live running configuration differ from what you expect.

Next, query Pods using the **entire** Service selector:

```shell
kubectl -n training get pods -l 'app.kubernetes.io/name=orders,app.kubernetes.io/instance=orders-main,app.kubernetes.io/component=api' -o wide
```

If you only run `-l app.kubernetes.io/name=orders`, you are checking a broader set than the actual selector and may miss a mismatched key.

Compare the output against the desired replica count, rollout state, and Pod types allowed to serve. During a rolling update, the Pod count may temporarily differ from the steady-state replica count; do not treat every discrepancy as a wrong selector.

### 7.2. Reading all EndpointSlices of the Service

```shell
kubectl -n training get endpointslices -l kubernetes.io/service-name=orders-service -o wide
kubectl -n training get endpointslices -l kubernetes.io/service-name=orders-service -o yaml
```

Cross-check:

- Namespace and the `kubernetes.io/service-name` label.
- Backend addresses against the Pod IPs of matching Pods.
- `targetRef` against the Pod identities.
- Backend port numbers against the corresponding listeners.
- `ready` and related terminating or serving conditions.

Do not manually edit IPs or readiness conditions in controller-managed slices to patch a selector bug. The controller may overwrite the data based on source state; fix the labels, selector, port, or the reason the Pod is not ready.

### 7.3. Testing from an actual client

Suppose a test Pod `CLIENT_POD` exists in the `training` namespace with the required tools and connectivity permission:

```shell
kubectl -n training exec CLIENT_POD -- nslookup orders-service
kubectl -n training exec CLIENT_POD -- curl -i --connect-timeout 3 --max-time 10 http://orders-service/api/instance
```

Replace `CLIENT_POD` with an actual Pod name. If the application environment lacks a shell or `curl`, use a diagnostic tool permitted by the environment rather than defaulting to installing utilities into a production runtime.

When you need to distinguish the path through the Service from the direct path to a Pod, replace `POD_IP` with the actual address:

```shell
kubectl -n training exec CLIENT_POD -- curl -i --connect-timeout 3 --max-time 10 http://POD_IP:8080/api/instance
```

For the direct request, use the **backend port**, not Service port `80`. Testing from the same client source makes the comparison more meaningful; policies may differ if the source or namespace changes.

### 7.4. Port-forward has verification limits

```shell
kubectl -n training port-forward service/orders-service 18080:80
```

This command is useful for accessing a Pod selected via the Service and its corresponding port. It does not fully test the ClusterIP flow, network dataplane, or every backend.

Port-forwarding directly to a Deployment can even succeed while the Service selector is broken, because that path does not rely on the Service selector. Do not use a single port-forward result to conclude that every client in the cluster can reach the Service.

The sequence of checking Service, DNS, selector, backend, and listener aligns with [Kubernetes: Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/).

## 8. Common selector errors and fixing the right source

### 8.1. Different keys or values

Error example:

```yaml
# Actual labels on Pod
metadata:
  labels:
    app: orders
    component: api
```

```yaml
# Service selector
spec:
  selector:
    application: orders
    component: api
```

`app` and `application` are two different keys. There is no mechanism that infers them as synonyms.

The fix is to agree on an official convention and update the manifest owning the labels or selector accordingly. Avoid hand-editing a single Pod: replacement Pods from the Deployment template will lose the manually added label.

### 8.2. Label exists only on the Deployment

If the Service requires `purpose: api` but that label only resides in `Deployment.metadata.labels`, the Pod set still fails the condition. Put the required label into the Pod template if it truly represents the Pod's identity.

Changing the Pod template can trigger a rollout; merely adding a label to the Deployment object does not add that label to running Pods.

### 8.3. Selector is too broad

A selector containing only `app.kubernetes.io/name: orders` may match the API, workers, or test builds in the same namespace. Workers not listening on HTTP can cause intermittent request failures; another API instance is even more dangerous because it returns seemingly valid responses from the wrong environment or version.

Add meaningful identifying dimensions such as `instance` and `component`. Do not add random labels just to make the result count match the current number of Pods.

### 8.4. Selector is too narrow

If the Service also selects `app.kubernetes.io/version: "1.0.0"`, Pods of version `"1.1.0"` will not be selected. After old Pods are all replaced, the Service may end up with no backends even though the new Deployment is healthy.

If the goal is a standard rolling update, keep the selector based on stable identity and use version for observation. Only include version or track in the selector when there is an explicit traffic-routing plan.

### 8.5. Same labels but different namespace

Service `training/orders-service` does not look up Pods in the `production` namespace via its selector. Adding a `namespace: production` label to the selector does not change this boundary either; that is just an arbitrary label, not the resource's namespace field.

Verify the actual `metadata.namespace` of both the Service and the Pods. Clients resolving a Service via a namespaced DNS name is a separate matter from the namespace a Service uses to select backends.

### 8.6. Selector left empty

Do not omit `spec.selector` or replace it with an empty map as a way to “select everything for testing”. For a Service without a selector, the control plane does not automatically populate backends from Pod labels in the manner of this example.

A selectorless Service can be valid in a design that manages EndpointSlices separately. However, that is a different model, not a temporary workaround for an unclear selector.

## 9. Designing selectors so rollouts do not drop traffic

### 9.1. Standard rolling update

In the main manifest:

- The Deployment's management selector uses `name + instance + component`.
- The Service uses the same stable identity dimensions.
- Version is placed on the Pod template for observability.
- New Pods only participate in normal serving after passing readiness.

When updating the image and version, you do not need to change the selector for the Service to see new Pods. During the transition, old and new Pods may coexist in the backend set depending on readiness status and rollout progress.

A new Pod being selected by labels does not guarantee a zero-loss transition. You must still account for shutdown, connection draining, state propagation time, and related policies.

### 9.2. Intentional blue–green

If you want two independent groups, you can organize them as:

| Group | Dedicated management identity | Label used to switch traffic |
| --- | --- | --- |
| Blue | instance `orders-blue` | `track: blue` |
| Green | instance `orders-green` | `track: green` |

Each Deployment has its own non-overlapping management selector. A traffic-switching Service can select `name=orders`, `component=api`, and `track=blue`, then switch to `track=green` once the new group meets requirements.

This Service's selector intentionally differs from the main selector in section 4; replace the entire condition set according to the design rather than leaving `instance=orders-main` behind in the old map.

Switching selectors is not an instantaneous synchronous operation across all connections or caches. Retain the ability to revert to the old group during the transition window and confirm live endpoints before decommissioning that group.

### 9.3. Canary without weights using labels alone

If a Service selects both stable and canary, Pod counts or selectors alone do not guarantee an exact request ratio such as `90/10`. Long-lived connections, connection pools, session affinity, and the dataplane all influence distribution.

When weighted policies, header matching, or test cohorts are needed, evaluate appropriate routing mechanisms. Do not ascribe traffic-ratio semantics to a label that Kubernetes does not interpret that way.

## 10. Relationship with Spring Cloud Kubernetes

### 10.1. Spring name does not create Services or Pod labels

`spring.application.name=orders-service` is a name in the Spring context. It does not automatically create a Service resource, rename `metadata.name`, or add Pod labels required by a selector.

You may deliberately align the Spring name and Service name for convenience with components that need to identify the local service instance. That still does not replace manifests.

An application calling `DiscoveryClient.getServices()` and seeing a Service name also does not prove `getInstances("orders-service")` has valid, reachable backends. Verify the instance list separately.

### 10.2. Two filtering layers target different objects

| Configuration | Which object does it filter? | Result |
| --- | --- | --- |
| `Service.spec.selector` | Pods in the Service's namespace | Kubernetes backend set |
| `spring.cloud.kubernetes.discovery.service-labels` | Service metadata labels | Set of Services considered by discovery |
| Client-side instance filtering or selection | Instances provided by the implementation | Target set the client can call |

Example of a client that only needs to discover business Services:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        service-labels:
          purpose: business
```

This map matches `Service.metadata.labels`. The Service in section 4 has `purpose: business`, so it satisfies that condition. Do not put `purpose` on Pods and assume the Service metadata filter will find it.

Discovery filters do not fix a broken selector. Conversely, a correct selector does not make a Service bypass a discovery filter that excludes it.

Discovery namespaces and RBAC are two additional conditions when the client uses the Kubernetes API. Do not open discovery across all namespaces or elevate permissions just to try fixing a mistyped label. With HTTP DiscoveryClient, configuration and resource read permissions reside on the relevant server component. See [Spring Cloud Kubernetes: DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

### 10.3. Distinguishing Pod mode and Service mode in LoadBalancer

Spring Cloud Kubernetes has LoadBalancer modes based on Pod instances or Services. Identify which path is active when diagnosing:

- `POD` mode uses instance information via DiscoveryClient; check addresses, ports, readiness, namespace, and data received by the client.
- `SERVICE` mode directs requests to the corresponding Service address; the Service still needs valid backends and port mappings.
- If you only use DNS to call Services, the application does not necessarily need Spring Cloud LoadBalancer.

In the example, Pod addresses use port `8080`, whereas the Service address uses port `80`. Do not mix the two address types just because they both represent `orders-service`.

Discovery caches or connection pools can also introduce observation lag after changing a selector. Do not conclude control plane data is wrong from a single request still reusing an old connection. See [Spring Cloud Kubernetes: LoadBalancer](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

### 10.4. Do not defeat the purpose of readiness

Discovery clients have an option to include not-ready addresses in certain monitoring scenarios. Do not enable this option to force business clients to call a Pod that is ineligible to serve.

When investigating, compare Kubernetes data against the include-not-ready setting and the backend API type the client version actually uses. Do not assume every client or version reads EndpointSlice just because you use EndpointSlice to inspect the cluster.

### 10.5. ConfigMap, Secret, and Configuration Watcher use different links

Names or labels used to find ConfigMaps and Secrets are not Service backend selectors. Likewise, labels watched by Configuration Watcher do not automatically turn a Pod into a backend.

When refreshing via HTTP to each instance, make sure the instance list and management port are accurate. Sending one refresh request through a load-balanced Service typically reaches only one backend; it does not prove all replicas received the new configuration.

Verify the Service first, then verify discovery, and only then verify refresh or load-balancing behavior. This avoids adding unnecessary Spring Cloud Kubernetes features just to mask a manifest error.

## 11. A diagnostic sequence with clear stopping points

| Step | Question | If not met, focus on |
| --- | --- | --- |
| 1 | Does the Service exist in the right namespace and name? | Resource and deployment scope |
| 2 | Do Pods match the full selector? | Keys, values, and label placement |
| 3 | Do those Pods have valid addresses and states? | Scheduling, startup, readiness, and lifecycle |
| 4 | Do EndpointSlices have the right backends and ports? | Named port, protocol, and controller data |
| 5 | Can the client connect directly to a valid backend? | Listener, policies, TLS, and HTTP permissions |
| 6 | Can the client call through Service and DNS? | DNS, dataplane, and network path |
| 7 | Does the Spring client see the right ServiceInstances? | Discovery filter, namespace, RBAC, and cache |
| 8 | Do business requests reach the right Pod type and allowed version? | Selector scope and release plan |

Do not make random changes across multiple layers at once. If querying by the full selector returns empty, resolve that evidence before changing dependencies or LoadBalancer configuration.

A few signals to read carefully:

- `404` indicates an HTTP server responded, though it may be an unintended server or path.
- `403` from the Kubernetes API relates to API permissions; `403` from the business API may relate to application policy.
- Timeouts can stem from ineligible backends, networking, or a slow application; a timeout alone does not prove the selector is wrong.
- A Service having an IP address does not mean it has working backends.
- Two replicas do not mean every two consecutive requests must go to two different Pods.

## 12. Hands-on lab and self-assessment

### 12.1. Practicing in a test namespace

Prepare an application with the `/api/instance` endpoint, a real image, and the manifests from section 4. If you save the manifests as `orders.yaml` in the practice project, you can check API acceptance first:

```shell
kubectl apply --dry-run=server -f orders.yaml
kubectl diff -f orders.yaml
```

Dry-run validates structure and relevant API-side conditions; it does not guarantee the Service has backends or requests will succeed. Check diff to see which resources will change before applying in the test environment.

After deploying, perform in order:

1. Query Pods using the full selector and read all EndpointSlices.
2. Call the identification endpoint via the Service from an in-cluster client.
3. In an isolated test Service, change one selector value to a nonexistent value. Observe DNS, matching Pods, and backend set; then restore it.
4. Evaluate a selector containing only the `name` label via Pod query, compared to the full selector. You do not even need to broaden the real Service to see the different candidate sets.
5. Run a rollout to a new version while keeping the selector stable. Observe which versions are selected during the transition phase.
6. Create a test configuration adding the old version condition to the Service selector to see why healthy new Pods still are not picked up.
7. If using DiscoveryClient, compare data seen by the client against the actual Service and backends; test the Service label filter separately.

Error-inducing changes should be done on clearly scoped practice resources. End each experiment by re-reading the configuration and confirming state has been restored.

### 12.2. Completion criteria

You should have evidence for three layers:

- **Right set:** the selector neither misses APIs that should serve nor accidentally includes workers or test builds.
- **Right target:** backends have valid addresses, ports, protocol, and readiness.
- **Right behavior:** requests from real clients reach the right API; replacing Pods or rolling out does not require modifying a selector meant to stay stable.

Answer these questions for yourself:

1. Why do a Deployment and Service with different names still link together properly?
2. Is a label in `Deployment.metadata.labels` enough for a Service to select Pods?
3. Why are two conditions in a Service selector not an OR operation?
4. When a Pod matches the selector but readiness fails, what additional data should you read?
5. If Service `80` targets `http` and the Pod defines `http=8080`, which port does a direct request to the Pod use?
6. Why is version generally better suited for observation rather than a fixed Service condition during a rolling update?
7. How do `discovery.service-labels` filters and `Service.spec.selector` differ in the objects they filter?
8. Why does seeing a Service name in discovery or DNS not prove the business endpoint is reachable?

A reliable manifest makes Pod identity, selector scope, and serving ports explicit. Once those three factors are verified alongside backend status, Spring Cloud Kubernetes integration rests on an explainable and testable path.
