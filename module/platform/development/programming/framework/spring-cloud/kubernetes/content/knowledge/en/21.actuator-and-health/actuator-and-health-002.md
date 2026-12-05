# HealthIndicators Related to Kubernetes and Service Discovery

## Objectives and Context

In the **Actuator and Health** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson helps you accurately interpret health signals when a Spring application runs on Kubernetes: what represents Pod information, what represents the DiscoveryClient check result, and what actually proves that a target service can handle requests.

Suppose `order-service` calls `catalog` via Spring Cloud LoadBalancer. Kubernetes still sees the container running, yet users cannot view products. An `UP` response is only meaningful when you know which check backs it. You need to trace three questions:

1. Is the `order-service` process alive and ready to accept traffic?
2. Is service discovery returning appropriate information?
3. Does an actual call path to `catalog` succeed?

This lesson uses examples with Spring Boot 3.5, Spring Cloud Commons 4.3, and Spring Cloud Kubernetes 3.3; Spring Cloud dependencies are managed by a compatible BOM. When using a different release train, cross-check contributor names, auto-configuration conditions, and Java packages against that version. The configuration snippets below are examples for a practice application, not a complete production deployment project.

## 1. Separate Health Layers Before Reading Actuator

| Signal | Question Answered | What It Does Not Prove |
| --- | --- | --- |
| Container running, Pod phase `Running` | How far has Kubernetes progressed in launching the workload? | That the application is ready to serve |
| `livenessState` | What is the internal liveness state of the application? | That the Kubernetes API and dependent services are healthy |
| `readinessState` | Is the application accepting traffic according to availability state? | That every business flow and dependency has been verified |
| `kubernetes` contributor | How does the application perceive its Kubernetes/Pod context? | That the entire cluster, node, or control plane is healthy |
| `discoveryComposite` / `discoveryClient` | What did the configured discovery checks return? | That `catalog` has usable instances and HTTP calls succeed |
| Checking a business request | Does a specific call path succeed under test conditions? | That all other call paths succeed |

Spring Boot provides two probe groups, `liveness` and `readiness`, based on application availability. When defining additional health groups, include only the contributors relevant to that group's decision. See [Spring Boot: Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

The observation flow can be visualized as follows:

~~~mermaid
flowchart TD
    K[Kubelet] --> L["GET /actuator/health/liveness"]
    K --> R["GET /actuator/health/readiness"]
    O[Operator] --> P["GET /actuator/health/platform"]
    P --> M["kubernetes: Pod context"]
    P --> D["discoveryComposite: discovery signal"]
    C[Business flow] --> LB[Spring Cloud LoadBalancer]
    LB --> I[Instance list from discovery]
    I --> T[Actual call to catalog]
~~~

The diagram separates the probe path from the business path so you can test each hypothesis. It does not imply that the health endpoint executes the full call path through LoadBalancer.

## 2. What Does the Kubernetes Contributor Reflect?

Spring Cloud Kubernetes' Pod Health Indicator can report the Pod name/IP, namespace, service account, node name/IP, and whether the application is running inside or outside Kubernetes. This contributor depends on the actual modules, beans, and environment conditions present. Do not expect that merely adding Actuator guarantees all metadata fields will appear. See [Pod Health Indicator, 3.3 line](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/pod-health-indicator.html).

This information is useful when correlating a discovery error with workload identity:

- Which namespace does the application think it is in?
- Which service account is the Pod using?
- Do the log entries and health output come from the same replica?
- Are you accidentally inspecting a local process instead of the Pod in the cluster?

**Interpretation limits:** Pod metadata is not a cluster health certification. For example, knowing the `health-lab` namespace does not prove the service account has permission to list Services in that namespace. Seeing a node name does not replace checking Node conditions either.

Previously read or in-memory cached values can also persist when API connectivity fails. Therefore, determine what operation the implementation actually performs before interpreting `UP` as "the API server was just called successfully".

You can disable this contributor independently:

~~~yaml
management:
  health:
    kubernetes:
      enabled: false
~~~

Disabling the health contributor does not disable DiscoveryClient functionality, ConfigMap reading, or Secret reading. If a health group has `include: kubernetes`, update the group's membership to match before restarting.

## 3. DiscoveryClientHealthIndicator and the Composite Contributor

### 3.1 Default Check

Spring Cloud Commons provides `DiscoveryClientHealthIndicator` and `DiscoveryCompositeHealthContributor`. In a typical setup, Actuator displays a `discoveryComposite` contributor containing a `discoveryClient` child component; the composite contributor may also contain other discovery indicators.

Configuration controlling the default indicator:

~~~yaml
spring:
  cloud:
    discovery:
      client:
        health-indicator:
          enabled: true
          include-description: false
          use-services-query: true
        composite-indicator:
          enabled: true
~~~

With `use-services-query: true`, the indicator calls `DiscoveryClient.getServices()`. When changed to `false`, it calls `DiscoveryClient.probe()`. The `include-description` flag controls the description field of the health result, not endpoint authorization. See [Spring Cloud Commons: Health Indicators](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/common-abstractions.html#_health_indicators).

Two distinct calls must be differentiated:

| Call | Expected Data Type | Example Question |
| --- | --- | --- |
| `getServices()` | Service IDs known to the client | What service names exist within the discovery scope? |
| `getInstances("catalog")` | Instances matching a service ID | Which addresses of `catalog` does the client currently know? |

A list containing the name `catalog` does not mean `catalog` has ready endpoints. A non-empty instance list does not confirm network connectivity, TLS, authentication, or business behavior on those instances either.

### 3.2 When Is It UP, DOWN, or UNKNOWN?

In the referenced Commons 4.3.0 implementation:

- Discovery initialization signal not yet received: the indicator returns `UNKNOWN`.
- Initialized, and the check call succeeds: returns `UP`.
- Check call throws an exception: returns `DOWN`.

The `getServices()` branch does not require the returned list to be non-empty to report `UP`. This is why `"services": []` can appear alongside `"status": "UP"`. See [DiscoveryClientHealthIndicator 4.3.0 source](https://raw.githubusercontent.com/spring-cloud/spring-cloud-commons/v4.3.0/spring-cloud-commons/src/main/java/org/springframework/cloud/client/discovery/health/DiscoveryClientHealthIndicator.java).

Interpretation for the `order-service` scenario:

| Observed Result | Valid Conclusion | Next Thing to Check |
| --- | --- | --- |
| Discovery `UP`, no service IDs | Check completed without throwing an exception | Namespace, filters, and actual Service list |
| Discovery `UP`, contains `catalog` | Client sees the service name | Instances, ready status, and ports |
| Discovery `DOWN`, `Forbidden` error in logs | An operation was denied permissions | Service account, resource, verb, namespace |
| Discovery `UNKNOWN` at startup | Indicator has not yet confirmed initialization | Startup progress, events, and implementation |
| Discovery `UP` during an API outage | Current check has not detected an error | Is the client reading a cache/informer or stale state? |

This table is a diagnostic guide, not a guarantee that every client reacts identically. Fabric8, Kubernetes Java Client, and HTTP DiscoveryClient fetch data through different paths. With HTTP DiscoveryClient, distinguish errors between the application and DiscoveryServer from errors between DiscoveryServer and the Kubernetes API.

### 3.3 probe() Is Not Automatically Cheaper

`use-services-query: false` can be helpful when listing the catalog is expensive. However, the default implementation of `DiscoveryClient.probe()` still calls `getServices()`. Only implementations that override it with a lighter operation make a corresponding difference. See [DiscoveryClient 4.3.0 contract](https://raw.githubusercontent.com/spring-cloud/spring-cloud-commons/v4.3.0/spring-cloud-commons/src/main/java/org/springframework/cloud/client/discovery/DiscoveryClient.java).

Therefore, before toggling the flag, identify which client is injected and measure check latency. Do not assume this flag issues a TCP ping, calls a business endpoint, or proves that discovery data was freshly synchronized.

To stop only the default check:

~~~properties
spring.cloud.discovery.client.health-indicator.enabled=false
~~~

To stop the composite contributor:

~~~properties
spring.cloud.discovery.client.composite-indicator.enabled=false
~~~

These two flags are different from disabling service discovery altogether. When disabling them, reconcile any health groups that reference the removed contributor.

## 4. Reading the Health Tree Instead of Just the Root Status

The abbreviated example below assumes the caller is authorized to view details and the corresponding contributors exist:

~~~json
{
  "status": "UP",
  "components": {
    "kubernetes": {
      "status": "UP"
    },
    "discoveryComposite": {
      "status": "UP",
      "components": {
        "discoveryClient": {
          "status": "UP",
          "details": {
            "services": ["order-service", "catalog"]
          }
        }
      }
    },
    "livenessState": {
      "status": "UP"
    },
    "readinessState": {
      "status": "UP"
    }
  }
}
~~~

`status` at the root level is the aggregated result, while `components` shows nested components and composites. Details may be hidden depending on visibility policy. The API also supports paths down to child components. See [Actuator Health API](https://docs.spring.io/spring-boot/3.5/api/rest/actuator/health.html).

In this illustrative tree, the paths to distinguish are:

~~~text
/actuator/health
/actuator/health/kubernetes
/actuator/health/discoveryComposite
/actuator/health/discoveryComposite/discoveryClient
/actuator/health/liveness
/actuator/health/readiness
~~~

Here, `liveness` and `readiness` are health groups; `livenessState` and `readinessState` are contributor IDs. `discoveryComposite/discoveryClient` is the path through a composite. Inspect the actual application's tree before using these names in monitoring or group configuration.

If the root endpoint only returns `{"status":"UP"}`, you cannot conclude that Kubernetes or discovery contributors do not exist. First check permissions to view components/details and the application's dependencies.

## 5. Configuring Groups to Serve Specific Decisions

### 5.1 Dependencies for the Practice Application

Assuming the project already has the web starter and a compatible Spring Cloud BOM, add Actuator and choose **one** Kubernetes client implementation. Example using Fabric8:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8</artifactId>
</dependency>
~~~

Do not add Fabric8, Kubernetes Java Client, and HTTP DiscoveryClient starters simultaneously just to generate more health entries. Each choice must match the application's architecture.

### 5.2 Baseline Configuration

Example `application.yml` for a Pod with both `kubernetes` and `discoveryComposite` contributors:

~~~yaml
server:
  port: 8080

spring:
  application:
    name: order-service
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        include-not-ready-addresses: false
    discovery:
      client:
        health-indicator:
          enabled: true
          include-description: false
          use-services-query: true
        composite-indicator:
          enabled: true

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
      show-components: never
      probes:
        enabled: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState
        platform:
          include: kubernetes,discoveryComposite
          show-details: when-authorized
          show-components: when-authorized
          roles: OPS
~~~

The paths in use are:

| Path | Primary Consumer | Role in Example |
| --- | --- | --- |
| `/actuator/health/liveness` | Kubelet | Internal liveness check |
| `/actuator/health/readiness` | Kubelet | Decision to accept traffic |
| `/actuator/health/platform` | Authorized operator | Platform integration diagnostics |

If a contributor listed in `include` does not exist, Spring Boot validates membership by default and may fail to start the application. Fix the dependencies or the member list for the environment; do not disable validation to mask a wrong name. The [Health Groups](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.health.groups) documentation describes how groups are structured.

`roles: OPS` controls permission to view health details via Actuator's mechanism. It does not create users, assign roles, or replace HTTP access rules. If the project uses Spring Security, you must allow kubelet to reach the two probe URLs and protect the diagnostic path appropriately. Do not place administrative credentials or Kubernetes API tokens into probe manifests.

When you need to inspect the tree in an isolated lab environment, you can temporarily set `show-details` and `show-components` on the `platform` group to `always`. Only do this when the endpoint path is access-restricted. Port-forwarding opens a network path to the Pod, but it does not automatically authenticate callers against Spring Security.

### 5.3 HTTP Status Is Part of the Probe Contract

With Spring Boot's default mapping:

| Health status | HTTP status |
| --- | --- |
| `UP` | `200` |
| `DOWN` | `503` |
| `OUT_OF_SERVICE` | `503` |
| `UNKNOWN` | `200` |

If you use `UNKNOWN` to represent a condition that must block traffic, you must define an appropriate mapping for that group. Kubelet does not parse JSON and automatically interpret `UNKNOWN` as an error. Avoid rules that turn every status from a diagnostic endpoint into a reason to restart the application.

## 6. Wiring Probes to the Container on the Right Port

This is a fragment of `spec.template.spec` in a Deployment; the image is only illustrative and the `health-lab` namespace must be prepared:

~~~yaml
serviceAccountName: order-service
containers:
  - name: order-service
    image: example/order-service:health-lab
    ports:
      - name: http
        containerPort: 8080
    env:
      - name: POD_NAMESPACE
        valueFrom:
          fieldRef:
            fieldPath: metadata.namespace
      - name: SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE
        valueFrom:
          fieldRef:
            fieldPath: metadata.namespace
    startupProbe:
      httpGet:
        path: /actuator/health/liveness
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 30
    livenessProbe:
      httpGet:
        path: /actuator/health/liveness
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
~~~

The startup probe allocates an initialization budget of roughly `30 × 5 = 150` seconds in this example; adjust according to real startup measurements. While the startup probe has not yet succeeded, Kubernetes does not run the liveness/readiness probes. Readiness failures mark the Pod not ready; enough liveness failures can cause the container to restart. See [Kubernetes Probe Concepts](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

HTTP probes treat status codes `200–399` as success, so avoid redirects to a login page. Measure both latency and HTTP status; a timed-out request does not become a success just because the eventual health state might be `UP`. See [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

In the example, probes share port `8080` with the application. If you separate `management.server.port`, consider enabling `management.endpoint.health.probes.add-additional-paths=true` and probing `/livez`, `/readyz` on the main port. This avoids situations where the management port keeps responding while the business HTTP server infrastructure is impaired.

Do not use the root `/actuator/health` as liveness just because the path is easy to remember: later adding an external check indicator could cause a Kubernetes API or dependency outage to trigger cascading restarts.

## 7. When You Need to Check a Required Service Specifically

`order-service` might see catalog discovery working yet fail to find any instances of `catalog`. If this condition matters, write an indicator with a narrow contract and name it accurately for what it measures.

The example below targets a Spring MVC application using the blocking `DiscoveryClient`. Place the class in a component-scanned package:

~~~java
package com.example.orders.health;

import java.util.List;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component("catalogInstances")
public class CatalogInstancesHealthIndicator implements HealthIndicator {

    private final DiscoveryClient discoveryClient;
    private final String serviceId;

    public CatalogInstancesHealthIndicator(
            DiscoveryClient discoveryClient,
            Environment environment) {
        this.discoveryClient = discoveryClient;
        this.serviceId =
                environment.getProperty("catalog.service-id", "catalog");
    }

    @Override
    public Health health() {
        try {
            List<ServiceInstance> instances =
                    discoveryClient.getInstances(serviceId);

            Health.Builder result = instances.isEmpty()
                    ? Health.down()
                    : Health.up();

            return result
                    .withDetail("check", "instance-discovery")
                    .withDetail("serviceId", serviceId)
                    .withDetail("instanceCount", instances.size())
                    .build();
        }
        catch (RuntimeException ex) {
            return Health.down()
                    .withDetail("check", "instance-discovery")
                    .withDetail("serviceId", serviceId)
                    .withDetail("reason", "discovery-query-failed")
                    .withDetail("errorType", ex.getClass().getSimpleName())
                    .build();
        }
    }
}
~~~

This indicator's contract is **"DiscoveryClient currently returns at least one instance of the selected service"**. It does not open an HTTP connection to those instances and does not use LoadBalancer to execute a request. The information may still reflect client caches or filters.

Initially, add `catalogInstances` to the diagnostic group:

~~~yaml
management:
  endpoint:
    health:
      group:
        platform:
          include: kubernetes,discoveryComposite,catalogInstances
~~~

This snippet replaces the `platform.include` value in the baseline configuration, rather than adding a duplicate `management` key to the same YAML document. Custom health beans also participate in overall health; the two probe groups retain their separate member lists.

If `catalog` is mandatory to serve **all** traffic, you may consider configuring:

~~~yaml
management:
  endpoint:
    health:
      group:
        readiness:
          include: readinessState,catalogInstances
~~~

Before applying this, decide the intended behavior when `catalog` loses all replicas:

- If `order-service` can still queue orders or return fallback data, pulling all replicas out of the Service removes a capability that is still useful.
- If every endpoint needs catalog immediately, removing instances from traffic may be right, provided you understand that a shared outage can make all of `order-service` unready.
- If some APIs require catalog and others do not, a Pod-wide readiness health group cannot express that distinction. Handle it in the call flow, or design appropriate deployment boundaries.

**Do not add `catalogInstances` to liveness.** Restarting `order-service` does not create `catalog` instances.

Do not check `order-service` itself as a required dependency based on its ready endpoint list: a Pod must be ready to appear in that list, yet would need to appear in the list to become ready. This dependency cycle can block bootstrap, especially for the first replica.

### Cost and Time Limits

The Java snippet above calls the synchronous client directly during the health request and does not apply a new timeout of its own. Connection/read timeouts must be configured on the actual client. For a reactive client, design an appropriate `ReactiveHealthIndicator` and avoid blocking calls directly on the event loop.

For example, with 120 replicas, each having a health request calling discovery every 5 seconds:

~~~text
120 / 5 = 24 logical calls per second
~~~

That is the number of logical calls to discovery; it is not necessarily 24 Kubernetes API requests because the implementation may read in-memory data. If monitoring, readiness, and the root health endpoint all trigger the indicator, total calls increase further.

When a check must make network calls, use finite timeouts, concurrency limits, and a snapshot mechanism storing a capture timestamp. If using a snapshot, define the acceptable data staleness age; do not stay `UP` indefinitely after the refresh loop has stopped. Kubelet's `timeoutSeconds` does not replace Java client timeouts.

## 8. RBAC: Distinguishing Application Permissions from Health Read Access

There are two independent authorization paths:

1. Operators or kubelet calling the application over HTTP: governed by the application's HTTP security and network policy.
2. The application's Kubernetes client calling the API server: uses a Kubernetes identity, typically the Pod's service account, and is controlled by RBAC.

A user permitted to view Actuator does not automatically get `list services` permission. Conversely, a service account allowed to read Services does not make Actuator URLs public.

The following example grants read permissions in **one namespace**, intended for a discovery lab using Services and Endpoints. The `health-lab` namespace must exist:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-service
  namespace: health-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-discovery-reader
  namespace: health-lab
rules:
  - apiGroups: [""]
    resources: ["services", "endpoints", "pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-discovery-reader
  namespace: health-lab
subjects:
  - kind: ServiceAccount
    name: order-service
    namespace: health-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-discovery-reader
~~~

The Role and RoleBinding are namespace-scoped as shown; they do not grant cluster-wide permissions. See [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

This is a starter template to check against real needs. Pod read permissions depend on which discovery/metadata paths are enabled; narrow them if the client does not use them. Do not grant Secret or ConfigMap read permissions just to make discovery health turn `UP`. Configuration features have separate permission requirements and must be evaluated independently.

If you choose discovery via EndpointSlice, the corresponding permission lives in the `discovery.k8s.io` API group:

~~~yaml
- apiGroups: ["discovery.k8s.io"]
  resources: ["endpointslices"]
  verbs: ["get", "list", "watch"]
~~~

This is the entry to merge into the Role's `rules` when using that feature. You must also enable the corresponding EndpointSlice mode and use a supporting client/cluster. Do not treat core API `endpoints` read access as permission to read `endpointslices`.

Spring Cloud Kubernetes provides `spring.cloud.kubernetes.discovery.use-endpoint-slices=true` and excludes non-ready addresses by default. See [DiscoveryClient for Kubernetes, 3.3 line](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

To verify permissions using the Pod's identity:

~~~powershell
kubectl auth can-i list services -n health-lab --as=system:serviceaccount:health-lab:order-service
kubectl auth can-i watch endpoints -n health-lab --as=system:serviceaccount:health-lab:order-service
kubectl auth can-i list endpointslices.discovery.k8s.io -n health-lab --as=system:serviceaccount:health-lab:order-service
~~~

The `--as` commands require impersonation permission for the account running `kubectl`. If impersonation is denied, that is not proof that the service account lacks resource read permissions; ask someone with appropriate privileges to run the check.

## 9. Practicing Hypothesis-Driven Health Inspection

The commands below are for a lab environment where both the application and `catalog` are deployed. Replace the Pod name with the actual name; do not send the literal `<order-pod-name>` string into the terminal.

### Step 1: Identify the Exact Replica and Identity

~~~powershell
kubectl -n health-lab get pods -l app=order-service -o wide
kubectl -n health-lab get pod <order-pod-name> -o jsonpath='{.spec.serviceAccountName}'
kubectl -n health-lab describe pod <order-pod-name>
~~~

Cross-check Pod name, IP, namespace, service account, restart count, and probe events. `Running` with a restart count of 0 can still coincide with `Ready=False`.

Read logs from the same observation window:

~~~powershell
kubectl -n health-lab logs <order-pod-name> --since=10m
~~~

Look for client initialization, namespace, informer sync, `401`, `403`, or timeout errors. Do not rely solely on the final exception line if earlier log lines contain the root cause.

### Step 2: Call the Right Health Groups

Open a terminal to keep port-forward running:

~~~powershell
kubectl -n health-lab port-forward pod/<order-pod-name> 18080:8080
~~~

In another terminal:

~~~powershell
curl.exe -i http://127.0.0.1:18080/actuator/health/liveness
curl.exe -i http://127.0.0.1:18080/actuator/health/readiness
curl.exe -i http://127.0.0.1:18080/actuator/health/platform
~~~

If `platform` requires authentication, use the authentication mechanism configured for the lab; port-forwarding does not bypass application rules. Inspect the contributor tree only when authorized to view it.

Record HTTP status, body, and response time separately. If liveness is `200`, readiness is `200`, and platform is `503`, this can be the exact expected outcome of separating groups: the application can still serve traffic while platform integration is experiencing an error.

### Step 3: Cross-Check Service Name and Endpoints

~~~powershell
kubectl -n health-lab get service catalog -o yaml
kubectl -n health-lab get endpoints catalog -o yaml
kubectl -n health-lab get endpointslices -l kubernetes.io/service-name=catalog -o yaml
~~~

Inspect the resource type your client actually uses. Cross-check the Service selector against Pod labels, port/targetPort, addresses, and ready status. A Service that exists without matching endpoints can still appear in `getServices()`.

If the application discovers only one namespace, do not compare its results against `kubectl get services -A` and conclude the client dropped data. Across multiple namespaces, service names can also collide; keep the lab scope clear.

### Step 4: Test the Business Call Path

From a network path equivalent to the application's, call a safe read endpoint on `catalog`, such as the lab's product lookup API. Compare the result with `catalogInstances`.

If you only port-forward directly to `catalog` from your workstation, you have only tested the workstation-to-Pod path; you have not proved `order-service` can reach `catalog` over the cluster network, Service DNS, or LoadBalancer.

For applications using Spring Cloud LoadBalancer, also verify service ID, selected port, instance list caching, timeouts, TLS, and target-side authentication. `DiscoveryClientHealthIndicator` does not validate these aspects on its own.

## 10. Scenario Matrix for Diagnostic Practice

Inject faults only in an isolated lab. For RBAC, replica, or filter changes, save the initial configuration to restore after the experiment; wait for client synchronization time before evaluating.

| Scenario | Observable Signal | Conclusion and Action |
| --- | --- | --- |
| `catalog` has no ready replicas | Service name still exists; `getInstances("catalog")` may be empty | General discovery `UP` is insufficient; inspect endpoints and the dedicated indicator |
| Wrong namespace configured | Discovery may be `UP` but missing the expected service | Compare client's actual namespace with where `catalog` is deployed |
| Service account lacks permissions | Logs show `403 Forbidden`; health may be `DOWN` or fail initialization | Read the exact resource/verb/namespace in the error and fix the Role |
| Connection error to API server | Client may error, initialize slowly, or still return cache | Check sync logs and data age; do not expect every client to turn `DOWN` immediately |
| `catalog` rejects authentication | Instances exist, discovery stays `UP`, business requests get `401/403` | Check credentials toward `catalog`; do not arbitrarily modify Kubernetes RBAC |
| NetworkPolicy blocks app-to-catalog path | Instance list exists, yet requests time out | Inspect network routes and policies on the data flow |
| Probe hits wrong port or is blocked by security | Kubelet reports failure while curl on another port succeeds | Cross-check URL, port, context path, HTTP status, and security |
| ConfigMap changed but Pod still uses old value | Kubernetes/discovery health may remain `UP` | Verify effective configuration and refresh mechanism; do not infer from health |

The last case ties into the broader scope of the module: ConfigMap, Secret, and Configuration Watcher handle loading or propagating configuration changes. The contributors in this lesson do not prove that a refresh reached all replicas, that beans received new values, or that new credentials worked.

If you need to observe configuration rollout, consider adding a non-sensitive configuration version number or update timestamp to appropriate telemetry. Do not place Secret contents, bearer tokens, or full environment variables into health details.

## 11. Choosing the Features You Actually Need

Start from how the application locates and calls services:

| Architecture | Sensible Observation Strategy |
| --- | --- |
| Calls Kubernetes Service via DNS, no DiscoveryClient | Use Spring Boot probes; monitor Services, endpoints, and real request errors |
| Uses DiscoveryClient to fetch instances for LoadBalancer | Add discovery health and an instance indicator for critical dependencies |
| Uses HTTP DiscoveryClient via DiscoveryServer | Observe client-to-server and server-to-Kubernetes separately |
| Only uses ConfigMap/Secret, no instance discovery needed | Focus on effective configuration; do not add discovery just for a contributor |
| Has fallbacks when a dependency fails | Put dependency checks in a diagnostic group; carefully weigh readiness impact |

`include-not-ready-addresses=true` may serve observation tools that need visibility into unready endpoints. For normal business flows, enabling it just to keep the instance list non-empty can cause callers to pick an unready Pod. Similarly, disabling an indicator only changes the health signal; it does not fix a wrong namespace, missing permissions, or broken network path.

## 12. Expected Outcomes After Practice

After completing the lab, you should have the following evidence:

- A health tree identifying the real contributor IDs and the client in use.
- Two probes dedicated solely to application liveness and readiness decisions, with appropriately restricted access on the diagnostic group.
- A comparison of `services` against `catalog` instances and endpoints demonstrating the limits of `UP`.
- A namespace or RBAC error explained with a specific identity, resource, and scope.
- A reasoned decision on whether checking `catalog` participates in readiness or serves observation only.

A useful health design must answer: **what is being checked, where the data comes from, how fresh the result is, and who acts when the check fails**.
