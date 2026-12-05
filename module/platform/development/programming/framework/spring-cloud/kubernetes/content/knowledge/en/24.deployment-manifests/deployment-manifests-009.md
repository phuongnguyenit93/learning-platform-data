# Deploying Discovery Server and Configuration Watcher When Needed

## Lesson Objectives

In the **Deployment Manifests** chapter of **SPRING_CLOUD_KUBERNETES**, not every application needs to add Discovery Server or Configuration Watcher. These two components serve different needs and introduce additional operational, authorization, and health-monitoring responsibilities.

After this lesson, you will be able to:

- Decide when to use Kubernetes Service/DNS, direct DiscoveryClient, or HTTP Discovery Server.
- Deploy Discovery Server with a ServiceAccount and permissions to read the service catalog within the required scope.
- Deploy Configuration Watcher when applications genuinely need refresh without replacing Pods.
- Properly link config source labels, Service names, application instances, and management endpoints.
- Verify each replica individually instead of concluding from a single call through a Service.
- Recognize refresh limitations, volume sync delays, and management-endpoint protection requirements.

This lesson uses the lab namespace `sck-controllers-lab`. The manifests are examples for learners to save and apply in the lab; replace all image digest placeholders before running. There are no real Secrets and no Secret-reading permissions need to be granted to components in the main example.

## 1. Start from requirements, not component names

| Actual requirement | Initial choice | Need extra controller/server? |
| --- | --- | --- |
| Call a service by a stable name | Kubernetes Service and DNS | Not necessarily |
| App needs instance list and metadata via DiscoveryClient | Fabric8 or Kubernetes Java Client | No Discovery Server needed if the app reads the API directly |
| Need DiscoveryClient yet want to centralize API read permissions in one service | HTTP DiscoveryClient and Discovery Server | Needs Discovery Server |
| Change config per release, rolling update acceptable | Versioned config resources and rollout | No Watcher needed |
| Need to change certain settings while keeping processes and Pods | Verified refresh and Configuration Watcher | May need Watcher |
| Already using Spring Cloud Bus for refresh | Evaluate Watcher messaging integration | Must account for broker and event scope |

An application may use:

- Neither component: call Services via DNS, load configuration at startup.
- Only Discovery Server: fetch instance info over HTTP, update configuration via rollouts.
- Only Configuration Watcher: read config from volumes, let Watcher use direct discovery via the Kubernetes API.
- Both: when both independent requirements exist.

Spring Cloud LoadBalancer can consume instance data inside a calling application. It does not by itself create a requirement for Discovery Server if the current discovery mechanism already satisfies the need.

## 2. Two distinct data flows

### 2.1. Discovery Server provides info, it does not proxy business requests

```text
Calling application
    |
    | HTTP DiscoveryClient fetches instance list
    v
Discovery Server ── ServiceAccount/RBAC ──> Kubernetes API
    |
    | returns addresses, ports, and metadata
    v
Calling application ── Business HTTP ──> target instance or service
```

Discovery Server is not Eureka Server even though examples often use port `8761`. Nor is it an API gateway or proxy automatically forwarding every request to target services.

An application outside the cluster obtaining Pod addresses does not mean it can reach those addresses. Routing, firewalls, and network policies must still be resolved.

Per [Discovery Server documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html), the HTTP API includes endpoints such as `/apps` and `/apps/{name}`, serving Spring Cloud Kubernetes's HTTP DiscoveryClient.

### 2.2. Watcher sends a signal, it does not push new values into every bean

```text
ConfigMap changes
    |
    +── kubelet syncs volume contents to Pods
    |
    +── Watcher receives event
              |
              | finds target ServiceInstances
              v
         POST refresh endpoint on each instance
              |
              v
         Spring reloads source and refreshes supported parts
```

Two processes happen in parallel: data arriving at Pods and the refresh signal arriving at the application. They do not automatically form a single transaction.

Watcher has HTTP and messaging implementations. The main example uses HTTP; Watcher uses its own Kubernetes DiscoveryClient to find instances, so it does not go through Discovery Server. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

## 3. Scope and assumptions of the lab

The example focuses on a single namespace, JVM applications, non-sensitive ConfigMaps, and HTTP refresh.

Before deploying:

1. Select compatible Spring Boot, Spring Cloud release train, and Spring Cloud Kubernetes versions.
2. Keep HTTP DiscoveryClient and Discovery Server on compatible versions; prefer matching Spring Cloud Kubernetes versions.
3. Choose verified controller image versions and pin digests.
4. Use a cluster supporting EndpointSlice; the controllers below enable this discovery path.
5. Use a CNI that enforces NetworkPolicy for the lab section exposing the refresh endpoint.

Illustrative properties are checked against Spring Cloud Kubernetes 5.1 documentation. Do not assume HA settings or properties from this generation exist in all older releases.

The permissions below are intentional:

| Identity | Read service catalog | Read ConfigMap | Read Secret |
| --- | --- | --- | --- |
| `discovery-server` | Yes, in lab namespace | No | No |
| `config-watcher` | Yes, to locate instances | Yes, to watch sources | No |
| `catalog-runtime` | No, reads volumes only | Not via API | No |

Mounting a ConfigMap into the application does not require API permissions for `catalog-runtime`. That responsibility is separate from the two controllers' permissions.

Create the namespace using manifest `namespace.yml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-controllers-lab
```

## 4. Deploying Discovery Server when HTTP discovery is needed

### 4.1. Dedicated ServiceAccount and RBAC

Save the manifests in this section as `discovery-server.yml`.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: discovery-server
  namespace: sck-controllers-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: discovery-catalog-reader
  namespace: sck-controllers-lab
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: discovery-catalog-reader
  namespace: sck-controllers-lab
subjects:
  - kind: ServiceAccount
    name: discovery-server
    namespace: sck-controllers-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: discovery-catalog-reader
```

The Role contains no Secrets, ConfigMaps, or workload edit permissions. It applies only within the lab namespace.

The example enables `spring.cloud.kubernetes.discovery.use-endpoint-slices=true`, so it grants permissions on `discovery.k8s.io/endpointslices`. If choosing the Endpoints path of another version, adjust both the property and corresponding resource permissions. See [EndpointSlice option in DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Do not add `cluster-admin` when encountering a 403 error. Inspect the resource and namespace in the error, then match the controller's exact call.

### 4.2. Deployment and Service

Append to the same file `discovery-server.yml`:

```yaml
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: k8s-discovery
  namespace: sck-controllers-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: k8s-discovery
  template:
    metadata:
      labels:
        app: k8s-discovery
    spec:
      serviceAccountName: discovery-server
      containers:
        - name: server
          image: springcloud/spring-cloud-kubernetes-discoveryserver@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8761
          env:
            - name: SERVER_PORT
              value: "8761"
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
              value: sck-controllers-lab
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_USE_ENDPOINT_SLICES
              value: "true"
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
            - name: MANAGEMENT_ENDPOINT_HEALTH_GROUP_LIVENESS_INCLUDE
              value: livenessState
            - name: MANAGEMENT_ENDPOINT_HEALTH_GROUP_READINESS_INCLUDE
              value: readinessState,kubernetes
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              memory: 512Mi
---
apiVersion: v1
kind: Service
metadata:
  name: k8s-discovery
  namespace: sck-controllers-lab
spec:
  type: ClusterIP
  selector:
    app: k8s-discovery
  ports:
    - name: http
      port: 8761
      targetPort: http
```

The Service creates the stable address `http://k8s-discovery.sck-controllers-lab.svc:8761`. Do not create a public Ingress solely for in-cluster applications to read discovery.

The example keeps liveness on process state, while readiness includes the controller image's Kubernetes health indicator. Verify the health groups against the pinned image; green probes do not replace testing `/apps` and catalog updates.

Two replicas improve HTTP availability, yet each replica keeps its own observed state and update lag. Do not treat two caches' outputs as instantaneously consistent.

Discovery data may contain internal addresses and metadata. Grant call access only to consumers that need it; do not put sensitive data in Service annotations exposed via metadata.

### 4.3. Configuring the application to call via HTTP

In the calling application, use the HTTP starter managed by the project's BOM:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-discoveryclient</artifactId>
</dependency>
```

Configuration:

```yaml
spring:
  application:
    name: order-service
  cloud:
    kubernetes:
      client:
        namespace: sck-controllers-lab
      discovery:
        discovery-server-url: http://k8s-discovery.sck-controllers-lab.svc:8761
```

The `discovery-server-url` property is listed in [Common application properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

Do not add direct discovery starters simultaneously without an explicit design for selecting the implementation. Callers using only HTTP discovery do not need Kubernetes catalog read permissions for that purpose; check other integrations before disabling ServiceAccount token mounting.

The namespace scope of HTTP discovery is configured on the server. Setting a namespace in the caller does not automatically expand the data the server is allowed to read.

Kubernetes manages service registration via Services and endpoints. An application does not need Eureka-style self-registration for Discovery Server to see it.

## 5. Preparing a refreshable application

The Watcher lab is independent of the Discovery Server section. The `catalog-service` application only needs Web, Actuator, and Spring Cloud Context, for example via `spring-cloud-starter`. The application itself does not need a discovery starter if it does not use DiscoveryClient.

### 5.1. Creating an endpoint to inspect non-sensitive values

Place the following class in a package scanned by `@SpringBootApplication`:

```java
package com.example.catalog;

import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RefreshScope
public class MessageController {

    private final String message;
    private final String podName;

    public MessageController(
            @Value("${demo.message}") String message,
            @Value("${POD_NAME:unknown}") String podName) {
        this.message = message;
        this.podName = podName;
    }

    @GetMapping("/demo/message")
    public Map<String, String> message() {
        return Map.of("message", message, "pod", podName);
    }
}
```

`@RefreshScope` allows the target object to be recreated after a refresh. The next call reads values reloaded by Spring; this is not a mechanism that automatically mutates every existing Java field. See [Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

Do not use illustrative endpoints to return tokens, passwords, or the entire Environment.

### 5.2. Fixed configuration in the application

```yaml
spring:
  application:
    name: catalog-service

server:
  port: 8080

management:
  server:
    port: 9090
  endpoints:
    web:
      exposure:
        include: health,refresh
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

This is a JVM lab application with Spring Cloud Context, without Spring Security enabled yet. Management port `9090` is separated from business port `8080` and restricted by NetworkPolicy in a later section.

In real environments, integrate authentication/mTLS on the management path and configure a compatible delivery mechanism on Watcher or a management proxy layer. Exposing an endpoint only makes it available; it does not automatically create credentials for Watcher.

## 6. Configuration source, Service, and target Pods

### 6.1. ConfigMap with watch label and refresh target

Save as `catalog-settings.yml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: sck-controllers-lab
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "catalog-service"
data:
  application.yml: |
    demo:
      message: "Initial value"
```

The example intentionally uses a ConfigMap name different from the application name to illustrate the target annotation. `immutable: true` is omitted because the lab updates data in the same resource.

Three parts must be understood separately:

- Label `spring.cloud.kubernetes.config: "true"` lets Watcher select sources to monitor.
- Annotation `spring.cloud.kubernetes.configmap.apps` names the target application in discovery.
- Contents of `data.application.yml` supply values when the application reads the source.

Adding the target annotation does not automatically create a volume or make the application read the ConfigMap. Adding the watch label also does not grant extra RBAC permissions to Watcher.

### 6.2. Application Deployment and Service

Save as `catalog-app.yml`, replacing the image placeholder with an application image containing the class and config above:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-runtime
  namespace: sck-controllers-lab
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
  namespace: sck-controllers-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-service
  template:
    metadata:
      labels:
        app: catalog-service
        discovery-client: "true"
    spec:
      serviceAccountName: catalog-runtime
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.com/catalog-service@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 9090
          env:
            - name: SPRING_CONFIG_IMPORT
              value: "file:/etc/catalog/application.yml"
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          volumeMounts:
            - name: settings
              mountPath: /etc/catalog
              readOnly: true
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
            periodSeconds: 10
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              memory: 512Mi
      volumes:
        - name: settings
          configMap:
            name: catalog-settings
            items:
              - key: application.yml
                path: application.yml
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-service
  namespace: sck-controllers-lab
  annotations:
    boot.spring.io/actuator: "http://:9090/actuator"
spec:
  type: ClusterIP
  selector:
    app: catalog-service
  ports:
    - name: http
      port: 8080
      targetPort: http
```

The Service exposes only the business port. The `boot.spring.io/actuator` annotation informs HTTP Watcher of the non-default management port and path; Watcher still needs network reachability to port `9090` on each instance.

The Pod label `discovery-client: "true"` here is solely for the NetworkPolicy example allowing calls to Discovery Server. It does not enable a DiscoveryClient in Java; remove it if not practicing HTTP discovery.

Do not use `subPath` for the ConfigMap file in this lesson because volume content synchronization is required. Nor should you expect values supplied via environment variables to change inside a running container.

## 7. Deploying Configuration Watcher independently

### 7.1. Permissions to read ConfigMaps and instance catalog

Save as `config-watcher.yml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-watcher
  namespace: sck-controllers-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configuration-events-reader
  namespace: sck-controllers-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps", "pods", "services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: configuration-events-reader
  namespace: sck-controllers-lab
subjects:
  - kind: ServiceAccount
    name: config-watcher
    namespace: sck-controllers-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: configuration-events-reader
```

ConfigMap permissions here allow reading data of resources in the namespace, not only viewing metadata with matching labels. Label filtering is an event-processing criterion, not an authorization boundary.

The Role grants no permission to edit Deployments for rollouts and no permission to read Secrets. This lesson uses HTTP refresh, so Watcher does not need to modify workloads.

### 7.2. Single-replica Deployment for the lab

Append to the same file:

```yaml
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-watcher
  namespace: sck-controllers-lab
spec:
  replicas: 1
  strategy:
    type: Recreate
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
          image: springcloud/spring-cloud-kubernetes-configuration-watcher@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8888
          env:
            - name: SERVER_PORT
              value: "8888"
            - name: SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0
              value: sck-controllers-lab
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
              value: sck-controllers-lab
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_USE_ENDPOINT_SLICES
              value: "true"
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_METADATA_ADD_ANNOTATIONS
              value: "true"
            - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_RELOAD_MONITORING_SECRETS
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
              value: "120000"
            - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_HA_ENABLED
              value: "false"
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
            - name: MANAGEMENT_ENDPOINT_HEALTH_GROUP_LIVENESS_INCLUDE
              value: livenessState
            - name: MANAGEMENT_ENDPOINT_HEALTH_GROUP_READINESS_INCLUDE
              value: readinessState
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              memory: 512Mi
```

Watcher receives events from Kubernetes and actively calls applications. It does not need an inbound Service to perform either task; only add a ClusterIP if consumers or observability needs require a stable address.

`Recreate` prevents two Watcher instances from overlapping during lab updates when HA is disabled. In return, there is a monitoring gap. This is not a production HA design.

Green readiness only proves the state selected for the probe. A configuration-update test is needed to verify the informer → discovery → refresh chain actually works.

### 7.3. Refresh delay is not a synchronization guarantee

`120000` is in milliseconds, i.e., 120 seconds. This is a sample wait period before emitting the signal so volumes have time to receive new data.

The wait period is not a barrier confirming every Pod has seen the new ConfigMap. If the cluster syncs more slowly, Watcher may send a refresh while the application is still reading the old file.

When diagnosing, compare the resource update timestamp, the time data arrives in the volume, and the refresh timestamp. Choose the delay based on cluster observations; if strict version guarantees are required, design version confirmation or use rollouts.

This example changes only a non-sensitive key. With Secrets, you must also evaluate credential rotation and impact on open connections; do not enable Secret watching simply because the image supports it.

## 8. Restricting connections to the management endpoint

Save as `network-policies.yml`. The policy set below assumes no other policy widens the corresponding ingress paths:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-application-and-management
  namespace: sck-controllers-lab
spec:
  podSelector:
    matchLabels:
      app: catalog-service
  policyTypes: ["Ingress"]
  ingress:
    - from:
        - podSelector: {}
      ports:
        - protocol: TCP
          port: 8080
    - from:
        - podSelector:
            matchLabels:
              app: config-watcher
      ports:
        - protocol: TCP
          port: 9090
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: discovery-authorized-callers
  namespace: sck-controllers-lab
spec:
  podSelector:
    matchLabels:
      app: k8s-discovery
  policyTypes: ["Ingress"]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              discovery-client: "true"
      ports:
        - protocol: TCP
          port: 8761
```

`podSelector` in these sources selects Pods in the same namespace. The first policy lets Pods in the lab call the business port, while opening the management port only to Watcher Pods matching the label.

NetworkPolicy requires CNI support and effective policies are additive. Labels are not tamper-proof identity proof; permissions to create/edit Pods in the namespace must also be controlled. See [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

The example restricts ingress only. If your environment enforces egress isolation, allow controllers to reach the API server/DNS and allow Watcher to reach the application's management port. Do not apply a policy blocking all egress and assume discovery will still work.

Test both an authorized Watcher and an unauthorized Pod attempting to reach the management port. Port-forward does not replace Pod-to-Pod network testing.

## 9. Applying and verifying each path

### 9.1. Creating resources as needed

Commands use Bash syntax. After replacing image placeholders:

```bash
kubectl apply -f namespace.yml
kubectl apply -f network-policies.yml
```

If practicing Discovery Server:

```bash
kubectl apply --dry-run=server -f discovery-server.yml
kubectl apply -f discovery-server.yml
kubectl -n sck-controllers-lab rollout status deployment/k8s-discovery --timeout=180s
```

If practicing Watcher:

```bash
kubectl apply -f catalog-settings.yml
kubectl apply --dry-run=server -f catalog-app.yml
kubectl apply -f catalog-app.yml
kubectl -n sck-controllers-lab rollout status deployment/catalog-service --timeout=180s

kubectl apply --dry-run=server -f config-watcher.yml
kubectl apply -f config-watcher.yml
kubectl -n sck-controllers-lab rollout status deployment/config-watcher --timeout=180s
```

Dry-run checks schema/admission; it does not prove RBAC, network paths, refresh capability, or that the image runs properly.

### 9.2. Verifying expected permissions

An operator account with impersonation permissions can run:

```bash
kubectl auth can-i list endpointslices.discovery.k8s.io \
  --as=system:serviceaccount:sck-controllers-lab:discovery-server \
  -n sck-controllers-lab

kubectl auth can-i watch configmaps \
  --as=system:serviceaccount:sck-controllers-lab:config-watcher \
  -n sck-controllers-lab

kubectl auth can-i list secrets \
  --as=system:serviceaccount:sck-controllers-lab:config-watcher \
  -n sck-controllers-lab

kubectl auth can-i list services \
  --as=system:serviceaccount:sck-controllers-lab:catalog-runtime \
  -n sck-controllers-lab
```

With the dedicated lab Roles and no inherited grants elsewhere, expect `yes`, `yes`, `no`, `no` respectively. If the command is not allowed to impersonate, you cannot use that error to draw conclusions about ServiceAccount permissions.

RBAC is additive. A Role omitting Secrets does not revoke a Secret grant coming from another binding. See [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 9.3. Testing Discovery Server

Use port-forward for local diagnostics:

```bash
kubectl -n sck-controllers-lab port-forward service/k8s-discovery 8761:8761
```

In another terminal:

```bash
curl -fsS http://localhost:8761/apps
curl -fsS http://localhost:8761/apps/catalog-service
```

The second command requires the application Service to have been created. Verify it contains the expected addresses/ports of Ready instances. Then test a real caller with the authorized label via Service DNS to verify both NetworkPolicy and HTTP client configuration.

Discovery Server sees `catalog-service` through Kubernetes resources even if the catalog application does not install HTTP DiscoveryClient. Seeing a Service name in `/apps` also does not prove business calls to returned addresses will succeed.

### 9.4. Verifying Watcher on each replica

List Pods and record names before changing configuration:

```bash
kubectl -n sck-controllers-lab get pods -l app=catalog-service
kubectl -n sck-controllers-lab logs deployment/config-watcher --tail=100
```

Pick one Pod:

```bash
POD=catalog-service-REPLACE_WITH_POD_NAME
kubectl -n sck-controllers-lab port-forward pod/"$POD" 8080:8080
```

In another terminal:

```bash
curl -fsS http://localhost:8080/demo/message
```

The output contains the Pod name and `"Initial value"`. Repeat for the remaining replica.

Edit **only the value** of `demo.message` in `catalog-settings.yml` to `"Value after refresh"`, then re-apply the ConfigMap:

```bash
kubectl apply -f catalog-settings.yml
kubectl -n sck-controllers-lab logs deployment/config-watcher --tail=100
```

Wait for volume sync and the configured delay, then inspect each Pod individually. Passing criteria:

- Both Pods return the new message.
- Pod names/UIDs stay unchanged and restart counts do not increase due to the refresh.
- No manual refresh call to individual Pods was needed to complete the Watcher verification.
- Logs show no RBAC errors, missing instances, or failed endpoint calls.

A single call through the Service may land on just one replica. It does not prove every instance was refreshed. Likewise, an HTTP 200 from the refresh call does not prove business beans/clients are using the new version; an endpoint verifying new behavior is the needed proof.

## 10. Operating beyond the lab: scope, HA, and correctness

### 10.1. Expanding namespaces has two halves

To make a controller watch additional namespaces, adjust both namespace selection settings and permissions in those namespaces.

You can place the ServiceAccount in an infrastructure namespace and create RoleBindings referencing that ServiceAccount in each application namespace. The `RoleBinding`'s namespace determines the scope of granted permissions, whereas the namespace in `subjects` identifies the ServiceAccount.

Do not enable `all-namespaces` and grant cluster-wide permissions just to avoid managing a namespace list. A broadly scoped controller increases blast radius if its configuration or credentials are compromised.

### 10.2. Do not mechanically increase Watcher replicas

Two independently running replicas may both fire refreshes for one change. Refresh actions and resource re-initialization must tolerate duplicate signals, even when leader election is used.

The 5.1 docs provide `spring.cloud.kubernetes.configuration.watcher.ha.enabled=true`, which uses leader election and requires `get/create/update` permissions on Leases in `coordination.k8s.io`. When using it, choose namespaces/locks matching granted permissions and test failover.

Do not merely change `replicas: 1` to `2` in the lab manifest and treat it as HA. For versions lacking this mechanism, choose a deployment approach verified by your team instead of assuming new properties take effect.

Watcher is not a durable business configuration audit log. After outages or leader changes, observe the active application versions and have a way to reconcile to the desired state.

### 10.3. Refresh does not replace every rollout

A rollout is required when:

- Changes affect bean structure or initialization paths not supporting refresh.
- Libraries/clients keep copies of configuration and are not properly recreated.
- Processes require switching an entire versioned config set with a clear rollback.
- Packaging or runtime does not support Context Refresh.

In particular, Context Refresh has limitations with Spring AOT/native images; do not assume a JVM HTTP Watcher design carries over unchanged to native images. For connection pools, TLS, and credentials, test the live underlying resources rather than checking property values alone.

When deleting a property, also do not assume refresh automatically resets beans to a fresh-startup state. Test the exact behavior the system requires.

### 10.4. Messaging is an alternative option with a different scope

Watcher can broadcast events via Spring Cloud Bus with suitable messaging configuration. That requires a broker, credentials, topology, and target-addressing mechanism.

Bus event scope is not automatically bounded by Kubernetes namespaces: other applications connected to the same broker can be affected depending on routing. Use it only when genuinely needed and when your team operates that messaging infrastructure.

For an application whose configuration rarely changes, rollouts can be easier to verify and recover than adding a new broker or controller.

## 11. Diagnosing along the flow instead of adding arbitrary permissions

| Symptom | What to inspect | How to resolve |
| --- | --- | --- |
| Discovery Server not Ready | Service/Pod/EndpointSlice permissions, cache startup, API | Verify exact API group and namespace |
| `/apps` lists name yet lacks expected instances | Service selector, endpoint Ready status, discovery scope | Cross-check Service and EndpointSlice |
| HTTP caller receives no data | Server URL, DNS, NetworkPolicy, client starter | Check each hop caller → server |
| Watcher misses changes | Reload namespaces, ConfigMap labels, watch permissions | Fix watch source before debugging refresh |
| Watcher gets event yet finds no target | `*.apps` annotation, Service name, discovery namespace | Align source and application identifiers |
| Calls wrong port/path | `boot.spring.io/actuator` annotation, metadata | Verify actual management address |
| Refresh returns 401/403 | App authentication, authorization, or CSRF | Configure management path and caller client accordingly |
| Refresh succeeds yet old value remains | Volume not synced yet, overridden source, non-refreshable bean | Check data and behavior on each Pod |
| Only one replica changes value | Missing instance target or checked only via Service | Count instances and check each Pod |
| Refresh sent multiple times | Multiple Watchers, overlapping rollouts, duplicate events | Check HA setup and idempotency to repeated signals |

When encountering 403, determine whether it comes from the Kubernetes API or the management endpoint. Those two errors belong to two separate authorization systems; adding a ConfigMap-reading Role will not fix HTTP refresh permissions.

Do not log Secrets, ServiceAccount tokens, or authentication headers while diagnosing. Log only namespaces, resource names, config versions, non-sensitive targets, and operation outcomes.

## 12. Hands-on lab and completion criteria

In the lab namespace:

1. Write an architectural decision: whether you need Discovery Server, Watcher, both, or neither; state the requirements driving that choice.
2. If using Discovery Server, demonstrate that the HTTP caller fetches instances within the allowed scope without having catalog API read permissions for that need.
3. If using Watcher, change a non-sensitive ConfigMap value and prove every replica changes behavior without replacing Pods.
4. Remove the watch label in a separate test run; explain why volumes may update while Watcher does not emit the expected signal.
5. Restore the label, then test a wrong target application name; locate the failure at the instance-discovery step.
6. Verify that an unauthorized Pod cannot reach the management port.
7. Confirm the Watcher ServiceAccount lacks Secret read permissions in the lab setup.
8. Document the procedure to fall back to rollouts if refresh fails to meet correctness or recovery requirements.

Your lab work meets the standard when you deploy only the needed components, specify exact permissions and network paths for each identity, and demonstrate impact at the target application rather than merely checking that controllers are Running.
