# Configuration Watcher Cannot Find the Right Application or Endpoint

## Objective and Scope

In the **Troubleshooting** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you through finding the breakpoint when Configuration Watcher sees a ConfigMap or Secret change but fails to refresh the right application. After this lesson, you can determine the target name, inspect instances returned by `DiscoveryClient`, reconstruct the refresh URL, and distinguish Kubernetes API errors from application HTTP errors.

Examples use the **HTTP** mechanism of Spring Cloud Kubernetes **3.3.x**, referencing source tag **v3.3.3**. That is a reference point for reading configurations in this lesson, not a requirement to upgrade or downgrade your system. When using another branch, consult documentation for the exact Watcher image version and application Spring Cloud BOM; do not mix defaults from different branches into one configuration.

You should know Services, Pods, ConfigMaps, Secrets, and how to read logs with `kubectl`. Commands are guidelines for a lab environment and have not been executed against a live cluster. The manifests below use namespace `shop`; this namespace must exist before deploying.

## 1. Troubleshoot Along the Path of a Single Refresh

An incident is often reported as "edited config, but the app didn't change." That description does not reveal whether the fault lies in Watcher, discovery, the endpoint, or how the application itself reads configuration.

```mermaid
flowchart TD
    A[ConfigMap or Secret changes] --> B[Watcher monitors the right namespace and source]
    B --> C[Source is eligible to emit notifications]
    C --> D[Target application name is resolved]
    D --> E[DiscoveryClient finds ServiceInstances]
    E --> F[Construct host, scheme, port, and path]
    F --> G[POST to each instance's refresh endpoint]
    G --> H[Application reloads configuration sources]
    H --> I[Beans and business behavior use new values]
```

Read the diagram from top to bottom and stop at the first edge lacking evidence:

| Question | Evidence needed |
| --- | --- |
| Did Watcher observe the change? | Logs matching the source edit timestamp, right namespace, and resource name |
| Was the change selected for notification? | Labels, annotations, and informer filters matching the running build |
| What was the target name resolved to? | Default source name or list in `*.apps` annotation |
| Are there instances for the target name? | Service exists, backends ready, discovery scope, and RBAC right |
| Which address did Watcher call? | Actual URL in DEBUG logs, including port and path |
| Did HTTP succeed? | Result of each request or corresponding connection error |
| Did configuration take effect? | A verification value on each Pod after the new source is ready |

"Watcher Pod is Running", "Service is reachable", and "HTTP returned 200" are observations at three different layers. Each observation confirms only the part of the path it actually tests.

In the HTTP mechanism, Watcher must notify discovered instances. Calling a load-balanced Service once hits only one backend per request; that result does not prove every replica refreshed. Adding Spring Cloud LoadBalancer to the application also does not fix the target name or URL built by Watcher.

## 2. Distinguish Name Types Before Editing Configuration

Use this consistent scenario throughout the lesson:

| Component | Example value | Role |
| --- | --- | --- |
| Namespace | `shop` | Scope for resources and permissions |
| Watcher Deployment | `config-watcher` | Runs the notification controller |
| Watcher ServiceAccount | `config-watcher` | Identity calling the Kubernetes API |
| ConfigMap | `orders-runtime` | Holds configuration data |
| Application Kubernetes Service | `orders-api` | Service ID to look up in HTTP discovery |
| Application Deployment | `orders-api` | Manages replicas |
| Pod label | `app: orders-api` | Matched by Service selector |
| `spring.application.name` | `orders-domain` | Logical name inside the Spring app |
| Business port | `8080` | Serves application requests |
| Management port | `9091` | Serves Actuator |
| Actuator base path | `/manage` | Refresh endpoint is `/manage/refresh` |

Names are intentionally distinct to make the mapping clear. In Kubernetes discovery, `getServices()` returns Service names; Deployment names or `spring.application.name` do not change the Service ID automatically. Thus, the HTTP-targeting annotation in this example must point to `orders-api`. [DiscoveryClient 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html)

### 2.1. Declare the Watched Source and Target Name

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
  namespace: shop
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "orders-api"
data:
  application.yaml: |
    lesson:
      revision: "r1"
    orders:
      banner: "Accepting orders"
```

In this lesson's 3.3.x baseline, label `spring.cloud.kubernetes.config: "true"` allows changes on this ConfigMap to trigger notifications; annotation `spring.cloud.kubernetes.configmap.apps` specifies the target name. Without the annotation, the source name `orders-runtime` is used as the target name. For Secrets, the corresponding pair is `spring.cloud.kubernetes.secret` and `spring.cloud.kubernetes.secret.apps`. [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html#_monitoring_configmaps_and_secrets)

Place control metadata in the right fields:

- `metadata.labels`: source selection condition.
- `metadata.annotations`: target application mapping details.
- `data` or `stringData`: values consumed by the application.

Writing `spring.cloud.kubernetes.configmap.apps` inside `data.application.yaml` does not create an annotation on the ConfigMap. Placing that annotation on the Deployment or Pod also does not substitute for annotating the source.

For shared configuration, the annotation value can be a list such as `"orders-api,billing-api"`. For profile-specific ConfigMaps such as `orders-runtime-prod`, specify the target Service explicitly rather than expecting a `-prod` suffix to be stripped automatically.

### 2.2. Two Independent Steps: Being Notified and Actually Reading the Source

The annotation only chooses which applications get notified. It does not configure the data source for the application.

If `orders-api` reads ConfigMap `orders-defaults`, receiving a refresh triggered by a change to `orders-runtime` can return HTTP success while business values stay unchanged. In this example, the application must mount and import `orders-runtime` itself. If the application reads via the Kubernetes API, check `config.sources` or the matching source name instead of checking volumes.

For Secrets, inspect only metadata and observability state needed to diagnose mappings; never include Secret contents in logs or incident snapshots.

## 3. Enable Observability and Confirm Watcher Scope

### 3.1. Watcher Configuration for the Lab

This is a separate controller Deployment in the same namespace as the application:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-watcher
  namespace: shop
spec:
  replicas: 1
  selector:
    matchLabels:
      app: config-watcher
  template:
    metadata:
      labels:
        app: config-watcher
    spec:
      serviceAccountName: config-watcher
      containers:
        - name: watcher
          image: springcloud/spring-cloud-kubernetes-configuration-watcher:3.3.3
          ports:
            - name: http
              containerPort: 8888
          env:
            - name: SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0
              value: "shop"
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
              value: "shop"
            - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
              value: "15000"
            - name: LOGGING_LEVEL_ORG_SPRINGFRAMEWORK_CLOUD_KUBERNETES_CONFIGURATION_WATCHER
              value: "DEBUG"
            - name: LOGGING_LEVEL_ORG_SPRINGFRAMEWORK_CLOUD_KUBERNETES_CLIENT_CONFIG_RELOAD
              value: "DEBUG"
            - name: LOGGING_LEVEL_ORG_SPRINGFRAMEWORK_CLOUD_KUBERNETES_COMMONS_CONFIG_RELOAD
              value: "DEBUG"
          readinessProbe:
            httpGet:
              port: http
              path: /actuator/health/readiness
          livenessProbe:
            httpGet:
              port: http
              path: /actuator/health/liveness
```

`reload.namespaces` is the scope for watching sources; `discovery.namespaces` is the scope for finding Services and instances. Check both on **Watcher**. Changing `spring.cloud.kubernetes.discovery.namespaces` on the target application does not change the controller's discovery.

`15000` is an illustrative lab delay in milliseconds; use it only when volume update lag in the lab has been observed to fit. Tag v3.3.3 declares a default `refreshDelay` of `120000` ms. Before reconfiguring, waiting a few seconds and concluding "Watcher is broken" is premature. [Watcher properties v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/ConfigurationWatcherConfigurationProperties.java)

This manifest serves single-controller diagnostics. It does not validate HA mechanisms of another version. Once investigation finishes, lower log levels per operational policy.

### 3.2. Collect Logs with Timestamps

Control-machine command examples use PowerShell:

```powershell
kubectl -n shop get deployment config-watcher -o yaml
kubectl -n shop get pods -l app=config-watcher -o wide
kubectl -n shop logs deployment/config-watcher --since=15m --timestamps=true
kubectl -n shop get configmap orders-runtime -o yaml
```

If Watcher restarted, also pull logs from the previous container:

```powershell
$WatcherPod = kubectl -n shop get pods -l app=config-watcher -o 'jsonpath={.items[0].metadata.name}'
kubectl -n shop logs $WatcherPod -c watcher --previous --timestamps=true
```

`--previous` only has data if the container had a prior run. If there are multiple Watcher replicas, collect logs from every Pod and inspect leader/coordination behavior for your deployed version.

Record the edit timestamp, new source `metadata.resourceVersion`, target name, and URL in logs. Do not assume every log line prints `resourceVersion` or uses identical phrasing across versions.

In v3.3.3, DEBUG logs contain a line with `Sending refresh request for`, the target name, and the URI. If you see that line, execution has reached building the HTTP request. If not, return to source scope, selection criteria, delay timing, and discovery; there is no need to touch the target endpoint yet. [HttpRefreshTrigger v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/HttpRefreshTrigger.java)

### 3.3. Distinguish Notification Labels from Informer Filters

On the 3.3 branch, if `SPRING_CLOUD_KUBERNETES_CONFIG_INFORMER_ENABLED=TRUE` is enabled, the `spring.cloud.kubernetes.config.informer.enabled: "true"` label must also be considered. A source with the notification label that gets filtered out at the informer step will never reach sending requests. [Watcher filter configuration 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html)

Do not copy Secret or label-selector defaults from a newer branch into this lab. Verify the exact effective configuration of the running image, especially if the image was customized.

## 4. Discovery Returns Wrong or Empty Instances: Check Service, Pod Health, and RBAC

### 4.1. Service Must Select the Right Pods

```powershell
kubectl -n shop get service orders-api -o yaml
kubectl -n shop get pods -l app=orders-api -o wide --show-labels
kubectl -n shop get endpoints orders-api -o yaml
kubectl -n shop get endpointslices -l kubernetes.io/service-name=orders-api -o yaml
```

Compare the Service's `spec.selector` directly against labels on the Deployment's **Pod template**. Labels on `Deployment.metadata.labels` do not automatically become Pod labels.

For each backend address, check:

1. The Pod belongs to the intended workload, not another Deployment accidentally sharing labels.
2. The Pod has an IP address and is Ready.
3. The backend port matches the actual listener.
4. That backend falls within Watcher's discovery scope.

An existing Service with a mismatched selector yields empty endpoints. A Pod that is Running but not Ready is also ineligible as a ready backend. Guidance on verifying selectors and Pod addresses is covered in [Kubernetes: Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/#does-the-service-have-any-endpointslices).

In the 3.3 baseline, `discovery.include-not-ready-addresses` defaults to `false`. Do not enable it just to hide empty discovery symptoms; find out why readiness fails first. [Discovery properties 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html)

If deeper health inspection is needed:

```powershell
$OrderPod = kubectl -n shop get pods -l app=orders-api -o 'jsonpath={.items[0].metadata.name}'
kubectl -n shop describe pod $OrderPod
kubectl -n shop logs $OrderPod --since=10m --timestamps=true
```

Inspect probe failures, restarts, and app startup errors. A probe hitting the wrong port or base path can exclude a Pod from discovery even while the Java process is running.

### 4.2. RBAC Must Belong to Watcher's Actual ServiceAccount

```powershell
kubectl -n shop get deployment config-watcher -o 'jsonpath={.spec.template.spec.serviceAccountName}'
kubectl auth can-i list configmaps -n shop --as=system:serviceaccount:shop:config-watcher
kubectl auth can-i watch configmaps -n shop --as=system:serviceaccount:shop:config-watcher
kubectl auth can-i list services -n shop --as=system:serviceaccount:shop:config-watcher
kubectl auth can-i list endpoints -n shop --as=system:serviceaccount:shop:config-watcher
kubectl auth can-i watch endpoints -n shop --as=system:serviceaccount:shop:config-watcher
kubectl auth can-i list pods -n shop --as=system:serviceaccount:shop:config-watcher
```

`--as` commands require the investigator account to have impersonation rights for that identity. An impersonation-denied error does not mean Watcher lacks source read rights. When you lack impersonation permissions, ask an admin to run the checks. [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/)

RBAC example for the stock 3.3.3 controller watching both ConfigMaps and Secrets and using Endpoints in namespace `shop`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-watcher
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-watcher-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps", "secrets", "services", "endpoints", "pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-watcher-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: config-watcher
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-watcher-reader
```

The stock image at this baseline enables Secret watching in its packaged config, so the example includes read rights for `secrets`. If your design uses only ConfigMaps, disable Secret watching appropriately for your version and narrow permissions to the features actually used. [Packaged config v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/resources/application.yml)

With the controller deployed in `ops` and sources in `shop`, the Role and RoleBinding reading the sources still live in `shop`, while `subjects[].namespace` is `ops`. Grant permissions in every namespace to be read, including the controller's own config sources if the controller imports from the Kubernetes API. Setting `all-namespaces=true` does not automatically grant permissions to the ServiceAccount.

If `spring.cloud.kubernetes.discovery.use-endpoint-slices=true` is enabled, add permissions matching the actual discovery resource used:

```yaml
- apiGroups: ["discovery.k8s.io"]
  resources: ["endpointslices"]
  verbs: ["get", "list", "watch"]
```

This is an additional rule entry inside a Role's `rules`, not a standalone manifest. Check both `list` and `watch` for `endpointslices.discovery.k8s.io`. In 3.3, EndpointSlice support defaults to `false`; Endpoints read rights do not cover EndpointSlices. [3.3 Properties catalog](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html)

### 4.3. When Resources Exist, Yet Discovery Stays Empty or Matches the Wrong Service

Check `discovery.service-labels`, `discovery.filter`, namespaces, and cache initialization state on **Watcher**. A syntactically valid filter can still exclude the target Service completely.

When watching multiple namespaces containing identically named Services, do not assume a bare name like `orders-api` represents only the intended environment. Narrow the scope or separate controllers per environment; check each instance's namespace in discovery info and verify actual hosts.

Being able to resolve DNS `orders-api.shop.svc` only shows a Service path works from the test location. Watcher also depends on the Kubernetes API and discovery cache; DNS success does not substitute for that evidence.

## 5. Reconstruct the Refresh URL Instead of Guessing from Ingress

### 5.1. URL Construction Rules in v3.3.3

For the refresh strategy, URL construction follows three steps:

1. Take `host` and `scheme` from `ServiceInstance`.
2. If instance metadata has key `boot.spring.io/actuator`, take port and base path from that annotation's URI.
3. Without that key, use `configuration.watcher.actuatorPort` if set; otherwise use the instance port. Base path comes from `configuration.watcher.actuatorPath`. Finally append `/refresh`.

Because the annotation takes precedence over global settings, editing Watcher's global port may have no effect on a Service still carrying an old annotation. At this tag, host and scheme still come from the instance; any host or scheme written inside the annotation does not replace them. [URI building in HttpRefreshTrigger v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/HttpRefreshTrigger.java)

Service example matching the scenario under study:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: shop
  annotations:
    boot.spring.io/actuator: "http://:9091/manage"
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

If an instance has host `10.42.1.21` and scheme `http`, the expected URL is:

```text
POST http://10.42.1.21:9091/manage/refresh
```

This IP address is illustrative; replace it with the real IP from logs. Port `9091` is the Pod's management listener, not Service port `80`. With this direct call pattern, the Service does not have to declare an extra management port for Watcher to connect to the Pod IP; the listener and network policy must still permit the connection.

The annotation must reside on the discovered **Service**. If it exists on the Service yet does not appear when building the URL, check `spring.cloud.kubernetes.discovery.metadata.add-annotations` and `metadata.annotations-prefix` on Watcher. Disabling annotation metadata or changing the prefix can break the key Watcher looks for. [Discovery metadata properties 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html)

Do not put `http://:9091/manage/refresh` into this example's annotation: Watcher appends the strategy suffix, producing `/manage/refresh/refresh`. Also do not use an Ingress URL like `/orders/manage` if that path only exists via reverse-proxy rewriting.

### 5.2. Global Configuration When Applications Share Management Conventions

You can set on **Watcher**:

```yaml
spring:
  cloud:
    kubernetes:
      configuration:
        watcher:
          actuatorPath: /manage
          actuatorPort: 9091
```

This is controller configuration, not business application configuration. Pick one clear convention: use global configuration for a uniform set of apps, or per-Service annotations when ports and paths differ. When switching to global settings, audit and clean up higher-precedence legacy annotations.

For multi-port Services, name ports clearly and check `primary-port-name` selection rather than relying on list order. Even when configuration looks right, the actual URL in logs remains the final proof of which address Watcher selected.

### 5.3. Effective Path of Spring Boot

Sample application configuration:

```yaml
server:
  port: 8080
spring:
  application:
    name: orders-domain
  config:
    import: "file:/etc/app-config/application.yaml"
management:
  server:
    port: 9091
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: health,refresh
  endpoint:
    health:
      probes:
        enabled: true
```

In this example there is no extra management base path or endpoint remap, so refresh lives at `9091/manage/refresh`. When using a dedicated management port, check `management.server.base-path`; when sharing the main port, check the application's context path. Also account for `management.endpoints.web.path-mapping` if the project renames endpoints. [Spring Boot 3.5: Monitoring over HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html)

Exposing `health` does not imply `refresh` is exposed. HTTP exposure, endpoint availability, and access permissions are separate requirements. Global excludes or access restrictions in your Spring Boot version can leave an endpoint unavailable even if listed in `include`. [Spring Boot 3.5: Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)

## 6. Does the Endpoint Exist, Is It Reachable, and Does It Allow POST?

### 6.1. Ensure the Application Has Spring Cloud Context

`refresh` is a Spring Cloud feature; adding Actuator alone to a plain Spring Boot app does not guarantee this endpoint exists. For a Spring Boot app with a `@SpringBootApplication` class, minimal dependencies for the volume-based example are:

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
        <artifactId>spring-cloud-starter</artifactId>
    </dependency>
</dependencies>
```

The XML assumes the project manages Boot and Spring Cloud versions via compatible parent/BOMs. Never pin library versions independently just to match a snippet.

Since this application reads mounted volume files, it does not need a Kubernetes discovery starter or Kubernetes API read permissions just to receive HTTP refresh. Watcher has its own `DiscoveryClient`. This selects features per deployment need: let the controller watch Kubernetes while the app receives notifications and reloads files.

### 6.2. Interpret HTTP Responses at the Right Layer

| Symptom | Next investigation direction |
| --- | --- |
| No request in logs after an appropriate wait | Source watching, filters, target name, discovery, and RBAC |
| HTTP 404 | Wrong URL, endpoint does not exist or is unexposed; also check proxy responses |
| HTTP 405 | Wrong HTTP method or mapping; refresh requires POST |
| HTTP 401 | Missing or invalid app/proxy authentication credentials |
| HTTP 403 | HTTP permissions, CSRF, or service mesh policy; identify which component returned the error |
| HTTP 301/302 or HTML login page | Request may be redirected; not proof the refresh endpoint ran |
| HTTP 5xx | Inspect app and proxy logs at the same timestamp; may fail loading or binding config |
| Connection refused | Wrong port, listener not running, or bound only to an address unreachable by other Pods |
| Timeout | Check NetworkPolicy, Pod networking, egress, ingress, and mesh |
| TLS error | Verify actual scheme, trust/certificates, and mTLS policy |
| HTTP 2xx, yet behavior stays old | Check loaded source, volume propagation timing, and consuming beans |

Read the host in the error to avoid confusing two cases that both say Forbidden: `403` from the Kubernetes API during list/watch is an RBAC issue; `403` from `PodIP:9091/manage/refresh` is an application or proxy HTTP issue. Granting more Kubernetes Roles does not automatically open Actuator access.

The ServiceAccount token used for the Kubernetes API does not automatically become valid credentials for Actuator. For apps requiring authentication, check the HTTP client configuration capabilities of your Watcher version or the integration mechanism chosen by your system. Never assume the stock controller automatically sends project-specific headers.

If Spring Security blocks POST due to CSRF, carve out a narrow exception for machine callers invoking the management endpoint while keeping appropriate authentication policies. Never disable all application security as a fix for a target-name bug.

### 6.3. Test from Two Locations to Isolate

**Testing the listener directly via port-forward** determines whether the application serves the endpoint:

```powershell
$OrderPod = kubectl -n shop get pods -l app=orders-api -o 'jsonpath={.items[0].metadata.name}'
kubectl -n shop port-forward pod/$OrderPod 19091:9091 18080:8080
```

Keep that terminal open. In another PowerShell terminal:

```powershell
curl.exe -i --connect-timeout 3 --max-time 10 http://localhost:19091/manage/health
curl.exe -i --connect-timeout 3 --max-time 10 -X POST http://localhost:19091/manage/refresh
```

If the app enforces authentication, the test must use appropriate credentials. The pair above assumes a lab setup without Spring Security enabled; lab management endpoints must only be tested over approved internal paths.

**Testing from Watcher's network namespace** verifies the call path the controller needs. If the Watcher container lacks `curl`, you can use an ephemeral debug container with an environment-approved tool image. The example below uses a pinned curl tag for the lab:

```powershell
$WatcherPod = kubectl -n shop get pods -l app=config-watcher -o 'jsonpath={.items[0].metadata.name}'
kubectl -n shop debug -it pod/$WatcherPod --image=curlimages/curl:8.12.1 --target=watcher -- sh
```

Inside the debug shell, replace the illustrative IP with the recorded live IP:

```sh
curl -i --connect-timeout 3 --max-time 10 -X POST http://10.42.1.21:9091/manage/refresh
```

Attaching a debug container requires cluster permissions. Sharing the network namespace tests a network path close to Watcher; when a service mesh or process/UID-based policy is active, also verify the real request's identity and proxy path.

Interpret results:

- Port-forward fails with 404: prioritize fixing the application endpoint or path.
- Port-forward succeeds, call from Watcher times out: prioritize checking networking and listeners.
- Both succeed, Watcher still calls wrongly: compare the controller's URI with the URI just tested.
- Only certain IPs fail: investigate per Pod or node; do not assume global configuration is fine.

Setting `management.server.address=127.0.0.1` on a dedicated management port can make in-Pod localhost tests pass while other Pods cannot connect. Bind addresses must fit Pod-to-Pod call paths. [Spring Boot: Management server address](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html#actuator.monitoring.customizing-management-server-address)

A standalone debug Pod with different labels or namespace is only a reference test if NetworkPolicies select on those attributes. Similarly, `port-forward` does not prove Pod-to-Pod connectivity works.

## 7. HTTP Succeeded: Verify the Config Source and Each Replica

### 7.1. Mount the Right Source So the App Gets New Data

Example Deployment for the sample application:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: app
          image: registry.example.com/learning/orders-api:lab
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 9091
          volumeMounts:
            - name: runtime-config
              mountPath: /etc/app-config
              readOnly: true
          readinessProbe:
            httpGet:
              port: management
              path: /manage/health/readiness
          livenessProbe:
            httpGet:
              port: management
              path: /manage/health/liveness
      volumes:
        - name: runtime-config
          configMap:
            name: orders-runtime
```

Replace `registry.example.com/learning/orders-api:lab` with the image you built from the lab app containing the config and Java classes in this lesson. That is an illustrative placeholder name, not a public image to pull.

The mount path must match `spring.config.import`. The ConfigMap resides in the same namespace as the application Pod. The import path in the example omits `optional:` so missing config files surface startup errors early.

There are three ways to consume configuration to distinguish:

| Delivery method | Implication for refresh |
| --- | --- |
| Mounted ConfigMap/Secret files | Wait for new file contents to reach the Pod before evaluating refresh |
| Environment variables from ConfigMap/Secret | Values inside a running process do not update automatically with the resource |
| PropertySource reading Kubernetes API | App must read the right source and hold needed API permissions |

For ConfigMap volumes, updates propagate over time; `subPath` mounts do not receive ConfigMap updates. Environment variables from ConfigMaps require Pod restarts to pick up new values. Thus, repeating POST calls will not fix an env-based source that keeps the old value. [Kubernetes: Mounted ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically)

In a lab using non-sensitive data, if the image contains `cat`, you can check:

```powershell
kubectl -n shop exec $OrderPod -c app -- cat /etc/app-config/application.yaml
```

Minimal images may omit `cat`; in that case use an environment-supported diagnostic tool. Never mistake a missing tool error for a mount failure.

Measure the interval from editing the ConfigMap until the file changes on each Pod, then pick `refreshDelay` with an appropriate margin. Fixed delays do not guarantee every Pod already received the file. If notification arrives before the new file lands, the app may refresh from stale data with no subsequent source edit to trigger another retry.

### 7.2. Build an Observation Endpoint Using Non-Sensitive Data

The lab app can use the following bean to verify values after refresh. Place classes in a package scanned by the app; here we use `example.orders`.

```java
package example.orders;

import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class OrdersView {

    private final String revision;
    private final String banner;

    public OrdersView(
            @Value("${lesson.revision:unset}") String revision,
            @Value("${orders.banner:unset}") String banner) {
        this.revision = revision;
        this.banner = banner;
    }

    public Map<String, String> snapshot() {
        return Map.of(
                "pod", System.getenv().getOrDefault("HOSTNAME", "local"),
                "revision", revision,
                "banner", banner);
    }
}
```

```java
package example.orders;

import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrdersDebugController {

    private final OrdersView view;

    public OrdersDebugController(OrdersView view) {
        this.view = view;
    }

    @GetMapping("/internal/config-revision")
    public Map<String, String> configurationRevision() {
        return view.snapshot();
    }
}
```

This is a lab-only observation endpoint holding a synthetic revision and message. When integrating into a real system, use internal observation points and appropriate verification values.

`@RefreshScope` invalidates the target object so the next invocation recreates it. Simply putting `@Value` on a regular singleton does not update injected fields. Refresh also has limitations by bean type; do not assume every `DataSource` or immutable object is recreated safely. [Spring Cloud Context: Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#_refresh_scope)

If `Environment` sees the new value while behavior stays old, look for copied strings, business caches, or beans outside refresh. If `Environment` itself is still old, check imports, profiles, and overriding sources; for example, a pre-set `ORDERS_BANNER` env var can override the file value.

### 7.3. Test Automatic and Manual Flows Separately

To test the **automatic flow**, keep resources and Watcher as above, then:

1. Confirm both Pods are Ready and the observation endpoint on each Pod returns `revision=r1`.
2. Collect timestamped Watcher logs; record the Pod and IP list.
3. Run `kubectl -n shop edit configmap orders-runtime`, changing only `lesson.revision` to `r2` and the banner message.
4. Observe file update timing and the configured delay window.
5. Locate the request and outcome for each instance in logs.
6. Query the observation endpoint on each Pod again, expecting `revision=r2`.
7. Cross-check Pod UIDs and restart counts to confirm this was an in-place refresh on running Pods.

To query the observation endpoint, use the previous section's Pod port-forward and a second terminal:

```powershell
curl.exe -sS http://localhost:18080/internal/config-revision
```

Stop port-forward, pick the next Pod, and repeat. Do not call multiple times through one Service and assume both replicas were verified.

A result log table might look like this (illustrative data):

| Pod | File has r2 | Refresh URL right | HTTP result | Observation endpoint |
| --- | --- | --- | --- | --- |
| `orders-api-…-a` | Yes | Yes | 200 | r2 |
| `orders-api-…-b` | Yes | Wrong port | Connection refused | r1 |

This table reveals a delivery failure to one instance. It gives a far clearer investigation lead than "works intermittently."

Use the **manual flow** to isolate after recording automatic results: wait for one Pod's file to show r2, POST directly to that exact Pod, then read that same Pod's observation endpoint. If r2 takes effect now, focus on the notification path or timing order. If still r1, focus on the application and data source.

Never manually POST before concluding an automatic test: doing so can hide the fact that Watcher never sent a successful request. A refresh response listing keys—even `[]`—also does not replace measuring behavior on every replica.

## 8. Three Failure Scenarios and How to Prove the Fix

### Scenario A: Wrong Target Application Name

**Observation:** ConfigMap `orders-runtime` has the right label; logs observe the change, yet no request reaches `orders-api`. The Service and both Pods are healthy.

**Isolation:** the source lacks the `spring.cloud.kubernetes.configmap.apps` annotation. The default name `orders-runtime` does not match Service ID `orders-api`. Changing the app's `spring.application.name` to `orders-runtime` will not change the Service discovery looks up.

**Fix in the lab:**

```powershell
kubectl -n shop annotate configmap orders-runtime spring.cloud.kubernetes.configmap.apps=orders-api --overwrite
```

Once metadata settles, make a fresh test data change and wait long enough. Confirm requests hit both Pod IPs, then confirm the new revision on both.

### Scenario B: Instance Found, but Receives 404

**Observation:** logs show `POST http://PodIP:9091/manage/refresh/refresh`; the app serves `/manage/refresh`.

**Isolation:** annotation `boot.spring.io/actuator` includes the `/refresh` suffix. Expanding endpoint exposure will not remove this duplicated path segment.

**Fix in the lab:**

```powershell
kubectl -n shop annotate service orders-api boot.spring.io/actuator=http://:9091/manage --overwrite
```

Make a new data edit and verify the URL no longer has the repeated suffix. Success is confirmed by the new request's HTTP status and the revision value on each Pod.

If logs still use the old URL, inspect instance metadata, discovery cache, and the actual Service selected before editing further configuration.

### Scenario C: Right URL, HTTP 200, Values Unchanged

**Observation:** both requests return 200, yet the observation endpoint still shows r1.

**Isolation by data:**

- File still r1: check mount source, propagation mechanism, and `subPath`.
- File already r2, but request arrived before file updated: tune ordering and delay based on measured times.
- File already r2 before request, yet Environment still r1: check imports, profiles, and overriding sources.
- Environment already r2, yet business state still r1: check beans, caches, and refresh capability of that component.

Do not switch to a shutdown strategy just to make symptoms disappear. If a component does not support hot reload and the system chooses controlled rollouts, follow that operational decision while documenting the update mechanism in use.

## 9. Criteria to Close an Incident

An incident resolution has sufficient evidence when you confirm:

- The changed source, namespace, and source-selection criteria are clear.
- The target application name matches the intended Service ID.
- Watcher has permissions and discovers only the needed scope.
- The instance list matches ready Pods.
- Scheme, host, port, and path in actual requests are right.
- Every instance requiring updates received notification successfully, or an individual cause is recorded.
- The new verification value is effective on each Pod after the new source is ready.

You can summarize the investigation in a brief record:

```text
Source: shop/orders-runtime, resourceVersion=<recorded value>
HTTP target: orders-api
Watcher / discovery scope: shop / shop
Controller version: <actual image tag or digest>
Test change: r1 -> r2
Expected / notified / effective instances: 2 / 2 / 2
Root cause: <broken edge in the diagnostic chain>
Applied change: <specific configuration field>
Evidence: <log timestamps and per-Pod results>
```

When an application only needs configuration at startup and already has a suitable rollout process, consider operating with that process. When hot updates are needed, choosing Configuration Watcher must go hand in hand with reloadable sources, refresh-capable components, and a way to verify effective state. `DiscoveryClient` serves the controller, while Spring Cloud LoadBalancer is needed only when the application requires client-side load balancing; each feature serves a distinct purpose in a deployment.

If the system uses the `bus-amqp` or `bus-kafka` profile, notifications shift to Spring Cloud Bus. In that case, check the broker, bindings, and event delivery instead of assuming Watcher POSTs directly to Pods. This lesson focuses on the HTTP mechanism to keep the diagnostic path consistent. [Configuration Watcher 3.3 messaging mechanism](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html#_messaging_implementation)
