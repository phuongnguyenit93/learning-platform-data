# Deploying the Watcher Separately From Business Applications

In the **Configuration Watcher** chapter of the **SPRING_CLOUD_KUBERNETES** module, the watcher is deployed as a separate operational component: it has its own Deployment, ServiceAccount, Kubernetes API read permissions, and independent release lifecycle. The business application remains responsible for loading configuration, validating data, and applying changes to the proper consumers.

Separating the watcher does not mean the application automatically understands every new configuration. It establishes a clear boundary between **detecting changes and sending signals** versus **reloading data and updating behavior**.

This lesson builds an HTTP-based lab: the watcher monitors ConfigMaps in a namespace, discovers application instances, and calls Actuator refresh on each instance. The lab runs two business replicas to verify updates per Pod.

After this lesson, you will be able to:

- Separate the responsibilities, identities, and permissions of the watcher from those of the application.
- Deploy the watcher via a separate Deployment and restrict watched namespaces.
- Map a ConfigMap properly to the application name searched by DiscoveryClient.
- Configure the route to Actuator when the application uses a dedicated management port.
- Verify both the refresh notification and the revision accepted by each replica.
- Identify prerequisites that must be added before using this model in production.

## 1. Deployment Boundary and Change Flow

In this lesson, "separately from business applications" means the watcher runs in Pods belonging to a different Deployment. The watcher is neither a sidecar placed next to each business replica nor an API watch loop embedded inside every application instance.

```mermaid
flowchart TD
    C["ConfigMap inventory-settings"] --> K["Kubernetes API"]
    K --> W["Deployment config-watcher"]
    K --> V["Config volume on each Pod"]
    W --> D["DiscoveryClient finds inventory-demo"]
    D --> P1["POST refresh to Pod A"]
    D --> P2["POST refresh to Pod B"]
    V --> R1["Application reloads data"]
    V --> R2["Application reloads data"]
    P1 --> R1
    P2 --> R2
    R1 --> B1["Consumer A applies revision"]
    R2 --> B2["Consumer B applies revision"]
```

Responsibilities are divided as follows:

| Component | Responsibility |
| --- | --- |
| Pipeline or configuration operator | Publishes validated candidates |
| Kubernetes | Stores resources and delivers data according to the chosen consumption method |
| Configuration Watcher | Receives eligible events, resolves targets, and sends notifications |
| Spring Application | Reloads sources, validates, and updates supported beans/consumers |
| Observability system | Confirms the actual revision on each replica |

Configuration Watcher supports both HTTP and Spring Cloud Bus paths. This lesson chooses HTTP to observe each step directly without requiring a broker. [Spring Cloud Kubernetes: Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Separating the Deployment provides independent permissioning, upgrades, and monitoring for the watcher. In return, the watcher becomes an operational component to maintain: losing the watcher can delay configuration updates even while the application continues serving traffic.

## 2. Version Scope and Lab Assumptions

The watcher example pins the image:

```text
springcloud/spring-cloud-kubernetes-configuration-watcher:3.3.3
```

This is an illustrative version from the 3.3 line, not a claim about the latest release. When moving to production, pin images by verified digest and use documentation matching that exact version.

The sample application uses Java 17 or newer, Spring Boot 3.5.x, and a compatible Spring Cloud BOM 2025.0.x. Patch versions are selected and locked in the practice project. Do not grab an arbitrary newer watcher image and assume all property names and behaviors remain identical to the example.

Other assumptions:

- One lab namespace: `watcher-lab`.
- The application runs two replicas; the watcher runs one replica.
- The application reads the ConfigMap via a volume without calling the Kubernetes API.
- The watcher monitors ConfigMaps only; Secret monitoring is disabled.
- Sample discovery uses `Endpoints` resources to match the selected 3.3 configuration.
- Connectivity exists from the watcher to the API server and to the management port of the Pods.
- Management endpoints are not exposed to the Internet.

Manifests, the application image, and the namespace in the following steps are prepared by the learner. There is no pre-built business image included in the lesson.

## 3. Naming Contract: Configuration Source Differs From Notification Target

The lab uses these identifiers:

| Identifier | Value |
| --- | --- |
| ConfigMap name | `inventory-settings` |
| Annotation specifying the target app for refresh | `inventory-demo` |
| Application's `spring.application.name` | `inventory-demo` |
| Kubernetes Service name | `inventory-demo` |
| Business Deployment | `inventory-demo` |
| Watcher Deployment | `config-watcher` |
| Business ServiceAccount | `inventory-app` |
| Watcher ServiceAccount | `config-watcher` |

The ConfigMap carries the label `spring.cloud.kubernetes.config: "true"` to participate in the notification flow. The annotation `spring.cloud.kubernetes.configmap.apps` specifies the name of the application to notify.

Without the target annotation, this version of the watcher uses the resource name as the application name. Because the lab ConfigMap is named `inventory-settings` while the Service is named `inventory-demo`, the annotation is required. [Source-to-application mapping source code, v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/WatcherUtil.java).

In Kubernetes discovery, the Service name is a key identifier for finding instances. Setting `spring.application.name` in Java alone does not create a Kubernetes Service and does not fix a misnamed Service. [Spring Cloud Kubernetes: DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

The label used to decide event processing is not an authorization boundary. A watcher with list/watch permissions on ConfigMaps in a namespace can still read ConfigMaps for which it does not emit refreshes.

## 4. Preparing a Refresh-Capable Business Application

The application must satisfy two requirements:

1. Expose a refresh endpoint via Spring Cloud Context/Actuator.
2. Have a consumer that actually picks up the new configuration after refresh.

The example below uses a simple policy displaying a banner. It holds no pools, connections, or background tasks, keeping focus on the watcher deployment path.

### 4.1. Dependencies and Startup Configuration

Required dependencies, with versions managed by an appropriate parent/BOM:

```xml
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
```

The lab application does not need a Kubernetes starter yet: the source is a mounted file, while API watching belongs to the watcher.

File `src/main/resources/application.yaml`:

```yaml
spring:
  application:
    name: inventory-demo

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
```

The business port is 8080, and the management port is 9090. Exposure only makes the endpoint reachable; it does not replace HTTP authentication or authorization.

### 4.2. A Consumer Recreated via Refresh Scope

File `InventoryApplication.java`:

```java
package com.example.inventory;

import java.util.Map;
import java.util.UUID;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class InventoryApplication {

    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }

    @Bean
    @RefreshScope
    DisplayPolicy displayPolicy(Environment environment) {
        return new DisplayPolicy(
                environment.getRequiredProperty("demo.revision"),
                environment.getRequiredProperty("demo.banner")
        );
    }

    public static class DisplayPolicy {

        private final String instanceId = UUID.randomUUID().toString();
        private final String revision;
        private final String banner;

        public DisplayPolicy(String revision, String banner) {
            if (!revision.matches("[A-Za-z0-9._-]{1,48}")) {
                throw new IllegalArgumentException("invalid demo revision");
            }
            if (banner.isBlank() || banner.length() > 120) {
                throw new IllegalArgumentException("invalid demo banner");
            }
            this.revision = revision;
            this.banner = banner;
        }

        public PolicyView snapshot() {
            return new PolicyView(instanceId, revision, banner);
        }
    }

    public record PolicyView(
            String instanceId,
            String revision,
            String banner
    ) {
    }

    @RestController
    public static class BannerController {

        private final DisplayPolicy policy;
        private final String podName;

        public BannerController(DisplayPolicy policy, Environment environment) {
            this.policy = policy;
            this.podName = environment.getProperty("POD_NAME", "local");
        }

        @GetMapping("/demo/banner")
        public Map<String, String> banner() {
            PolicyView current = policy.snapshot();
            return Map.of(
                    "pod", podName,
                    "targetId", current.instanceId(),
                    "revision", current.revision(),
                    "banner", current.banner()
            );
        }
    }
}
```

`DisplayPolicy` is a non-final target; the controller calls through the Spring-injected bean. Each target holds an immutable revision/banner pair, so the observation endpoint returns the data accepted by the consumer.

Refresh scope allows recreating the target after refresh; it does not make every singleton or external resource change automatically. Clients, pools, and beans that copy configuration values must be evaluated individually. [Spring Cloud Context: Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html#refresh-scope).

The sample omits Spring Security to keep testing concise. The network restriction section below is a lab setup; production environments require an authenticated management path compatible with the watcher.

## 5. Deploying the Source and Two Business Replicas

Create the namespace with `namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: watcher-lab
```

File `inventory-config.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: inventory-settings
  namespace: watcher-lab
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "inventory-demo"
data:
  application.yaml: |-
    demo:
      revision: inventory-r1
      banner: "Inventory is operating normally"
```

File `inventory-app.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: inventory-app
  namespace: watcher-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-demo
  namespace: watcher-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: inventory-demo
  template:
    metadata:
      labels:
        app: inventory-demo
    spec:
      serviceAccountName: inventory-app
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.test/training/inventory-demo:lab
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 9090
          env:
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: file:/etc/inventory/application.yaml
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          volumeMounts:
            - name: app-config
              mountPath: /etc/inventory
              readOnly: true
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
            periodSeconds: 5
            failureThreshold: 24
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
      volumes:
        - name: app-config
          configMap:
            name: inventory-settings
---
apiVersion: v1
kind: Service
metadata:
  name: inventory-demo
  namespace: watcher-lab
  annotations:
    boot.spring.io/actuator: "http://:9090/actuator"
spec:
  selector:
    app: inventory-demo
  ports:
    - name: http
      port: 8080
      targetPort: http
```

Replace the business image with a real image containing the application. Do not add a RoleBinding for `inventory-app` just to read the mounted ConfigMap file.

`SPRING_CONFIG_ADDITIONAL_LOCATION` makes Spring Boot read an additional external file. Without `optional:`, this is a mandatory source in the lab; also check overriding sources if the effective value differs from expectations. [Spring Boot: externalized configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

Mounting the full directory allows receiving volume updates; avoid `subPath` for this path. Volume data updates with a delay, whereas environment variables from a ConfigMap do not automatically change inside a running container. [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

The `boot.spring.io/actuator` annotation provides the management path and port. The watcher still uses the discovered instance host and substitutes the path and port from the metadata; the annotation does not need to point to a shared Service hostname. [HttpRefreshTrigger source code, v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/HttpRefreshTrigger.java).

You do not need to expose port 9090 on the Service for the watcher to call the Pod IP directly along that route. Make sure the application listens on the management port on an address reachable by the watcher.

## 6. Dedicated ServiceAccount and RBAC for the Watcher

File `watcher-rbac.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-watcher
  namespace: watcher-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-watcher-reader
  namespace: watcher-lab
rules:
  - apiGroups: [""]
    resources:
      - configmaps
      - services
      - endpoints
      - pods
    verbs:
      - get
      - list
      - watch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-watcher-reader
  namespace: watcher-lab
subjects:
  - kind: ServiceAccount
    name: config-watcher
    namespace: watcher-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-watcher-reader
```

The Role is scoped to a single namespace and grants read operations only. It does not allow the watcher to edit Deployments, delete Pods, or update ConfigMaps.

`list/watch` has a broader scope than a `get` by name. Event labels do not turn read permissions into permission to read only objects carrying that label. If stricter restriction is required, design the identity, namespaces, and API client access patterns accordingly. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

The lab does not grant Secret read permissions. This must be paired with disabling the corresponding feature in the watcher; lacking permissions while still running a Secret informer produces errors rather than a clean design.

If using EndpointSlice, update the discovery configuration and grant permissions for `endpointslices` in the `discovery.k8s.io` API group. The sample retains `Endpoints` to match the illustrative branch; the Endpoints API is deprecated as of Kubernetes 1.33, so upgrade plans should re-evaluate this choice. [Kubernetes Service: Endpoints](https://kubernetes.io/docs/concepts/services-networking/service/#endpoints-deprecated).

## 7. Independent Watcher Deployment

File `watcher-deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-watcher
  namespace: watcher-lab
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
      automountServiceAccountToken: true
      containers:
        - name: watcher
          image: springcloud/spring-cloud-kubernetes-configuration-watcher:3.3.3
          ports:
            - name: http
              containerPort: 8888
          env:
            - name: SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0
              value: watcher-lab
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
              value: watcher-lab
            - name: SPRING_CLOUD_KUBERNETES_RELOAD_MONITORINGSECRETS
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_USEENDPOINTSLICES
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
              value: "15000"
            - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHSTRATEGY
              value: REFRESH
            - name: LOGGING_LEVEL_ORG_SPRINGFRAMEWORK_CLOUD_KUBERNETES_CONFIGURATION_WATCHER
              value: DEBUG
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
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
              cpu: 500m
              memory: 512Mi
```

Resource limits are merely a lab starting point, not load-test measurements. Number of sources, number of instances, change frequency, and client version all affect resource requirements.

Summary of key configuration settings:

| Setting | Purpose |
| --- | --- |
| `reload.namespaces[0]` | Scope of configuration events |
| `discovery.namespaces[0]` | Scope for finding target instances to notify |
| `reload.monitoring-secrets=false` | Do not start Secret watching for the lab |
| `secrets.enabled=false` | Disable the corresponding Secrets PropertySource |
| `discovery.use-endpoint-slices=false` | Lock the discovery selection to match the sample |
| `configuration.watcher.refresh-delay` | Wait before sending notifications |
| `configuration.watcher.refresh-strategy=REFRESH` | Choose refresh rather than requesting shutdown |
| `automountServiceAccountToken=true` | Provide identity for the client calling the Kubernetes API |

In environment variable names, hyphens in property names are stripped; thus `monitoring-secrets` becomes `MONITORINGSECRETS`, and `refresh-delay` becomes `REFRESHDELAY`.

The v3.3.3 image ships with Secret watching enabled in its packaged configuration; the lab overrides it explicitly rather than merely omitting Secret permissions from the Role. [Default configuration of image v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/resources/application.yml). The informer mechanism checks `monitoringSecrets` before watching. [Secrets change detector source code](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-client-config/src/main/java/org/springframework/cloud/kubernetes/client/config/reload/KubernetesClientEventBasedSecretsChangeDetector.java).

The two namespace scopes are declared separately because "seeing a source change" and "finding instances" are two distinct steps. Do not enable `all-namespaces` to paper over a naming error or a broken RoleBinding.

`15000` for refresh delay means 15 seconds in this version's binding type. It is a lab parameter, not a guarantee that volume files are updated on every cluster. [Watcher properties v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/ConfigurationWatcherConfigurationProperties.java).

`Recreate` avoids intentionally overlapping two watchers during lab Deployment updates, though it introduces a brief monitoring gap. A single replica can still re-receive events after reconnecting; this choice does not establish exactly-once delivery.

Because the watcher initiates outbound calls, the lab flow does not need a dedicated Service for port 8888. Kubelet can probe the Pod directly. If monitoring infrastructure needs a Service to scrape or discover it, add that resource based on actual needs.

## 8. Restricting Network Access to Actuator

Example `app-network-policy.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: inventory-management
  namespace: watcher-lab
spec:
  podSelector:
    matchLabels:
      app: inventory-demo
  policyTypes:
    - Ingress
  ingress:
    - ports:
        - protocol: TCP
          port: 8080
    - from:
        - podSelector:
            matchLabels:
              app: config-watcher
      ports:
        - protocol: TCP
          port: 9090
```

In the lab, business port 8080 permits ingress, whereas port 9090 is allowed by this rule only from Pods carrying the watcher label in the same namespace. A CNI supporting NetworkPolicy must be present, and other active policies must be checked; allow rules are additive. [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

NetworkPolicy operates at the connection/port level and does not distinguish `/actuator/refresh` from another path on the same port. Nor does it turn Pod labels into ServiceAccount-based HTTP authentication.

If the environment has default-deny egress, you must allow the watcher to reach the API server, DNS where needed, and the management port of target Pods. Rules for the API server address depend on topology/CNI; do not copy a sample CIDR and assume it is right.

The sample does not configure credentials for Actuator calls. The ServiceAccount token used with the API server does not automatically become a valid credential for Spring endpoints. If Actuator requires authentication, you need a supported and verified calling pattern, such as proxy/service mesh integration or an appropriately extended watcher image. Do not assume an arbitrary environment variable will cause the image to send an `Authorization` header.

## 9. Deploying in Order and Verifying Identity

The commands below use context `lab`; substitute your test context.

```bash
kubectl --context lab apply -f namespace.yaml
kubectl --context lab apply -f inventory-config.yaml
kubectl --context lab apply -f inventory-app.yaml
kubectl --context lab apply -f app-network-policy.yaml
kubectl --context lab apply -f watcher-rbac.yaml
kubectl --context lab apply -f watcher-deployment.yaml
kubectl --context lab -n watcher-lab rollout status deployment/inventory-demo --timeout=180s
kubectl --context lab -n watcher-lab rollout status deployment/config-watcher --timeout=180s
```

Inspect Pods and watcher logs:

```bash
kubectl --context lab -n watcher-lab get pods -o wide
kubectl --context lab -n watcher-lab logs deployment/config-watcher --tail=200
kubectl --context lab -n watcher-lab get service inventory-demo
kubectl --context lab -n watcher-lab get endpoints inventory-demo
```

For operators with impersonation privileges, check the watcher's identity:

```bash
kubectl --context lab -n watcher-lab auth can-i list configmaps --as=system:serviceaccount:watcher-lab:config-watcher
kubectl --context lab -n watcher-lab auth can-i watch configmaps --as=system:serviceaccount:watcher-lab:config-watcher
kubectl --context lab -n watcher-lab auth can-i list services --as=system:serviceaccount:watcher-lab:config-watcher
kubectl --context lab -n watcher-lab auth can-i list endpoints --as=system:serviceaccount:watcher-lab:config-watcher
kubectl --context lab -n watcher-lab auth can-i get secrets --as=system:serviceaccount:watcher-lab:config-watcher
kubectl --context lab -n watcher-lab auth can-i list configmaps --as=system:serviceaccount:watcher-lab:inventory-app
```

In an environment with no grants outside the lab, the first four commands are expected to return `yes`; the last two are expected to return `no`.

`auth can-i` checks authorization; it does not prove that a token is mounted into the Pod, that API connectivity works, or that the route to Actuator is correct. `--as` requires impersonation permissions; if permissions depend on groups, simulate the proper groups or test using the real identity. [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Also verify that both Deployments use the expected `serviceAccountName`. Do not infer that they share or differ in identity just because they sit in the same namespace.

## 10. Verifying From ConfigMap Change to Each Replica

### 10.1. Recording the Initial State

List the two business Pods:

```bash
kubectl --context lab -n watcher-lab get pods -l app=inventory-demo -o wide
```

Pick each Pod and port-forward to the business port, for example:

```bash
kubectl --context lab -n watcher-lab port-forward pod/<pod-a> 18080:8080
```

In another terminal:

```bash
curl http://localhost:18080/demo/banner
```

Repeat for Pod B, using a different local port if needed. The initial output must report the matching Pod name and `revision = inventory-r1`.

Record the UID, restart count, and `targetId` to distinguish target refresh from Pod replacement:

```bash
kubectl --context lab -n watcher-lab get pod <pod-a> -o jsonpath='{.metadata.uid}{" "}{.status.containerStatuses[0].restartCount}{"\n"}'
```

### 10.2. Publishing a New Revision

Edit only the data section in the ConfigMap:

```yaml
demo:
  revision: inventory-r2
  banner: "Inventory is applying the new processing schedule"
```

Keep the label, annotation, and resource name intact, then apply:

```bash
kubectl --context lab apply -f inventory-config.yaml
kubectl --context lab -n watcher-lab logs deployment/config-watcher --tail=200
```

Do not trigger refresh manually during the step proving automatic watcher behavior, as doing so invalidates the evidence of what caused the change.

Monitor until a defined operational deadline that accounts for watch latency, refresh delay, volume propagation, and application processing. Collect results separately from both Pods.

| Observation | Expected Result |
| --- | --- |
| ConfigMap on API server | `inventory-r2` |
| Watcher | Receives event, schedules notification to `inventory-demo` |
| HTTP route | Calls instances on management port 9090 |
| Pod A | New banner, `inventory-r2`, new target |
| Pod B | New banner, `inventory-r2`, new target |
| UID/restart count | Unchanged by the refresh experiment |

A watcher log showing HTTP success only confirms part of the path. The completion condition is that every consumer in the deployment scope returns the expected revision and behaves properly.

The watcher's HTTP implementation resolves the list of instances and sends a `POST` to each instance; therefore, do not replace it with a single call through a ClusterIP and assume all replicas received it. [HTTP dispatch flow v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/HttpRefreshTrigger.java).

If a Pod has not updated, inspect the file inside that specific Pod using an authorized diagnostic method. Minimal images may lack a shell or `cat`; do not treat missing tools as proof that the volume did not update.

### 10.3. Intentional Fault Tests

Run each variant separately in the lab and then restore:

| Variant | What to Observe |
| --- | --- |
| Remove `spring.cloud.kubernetes.config` label | Resource may still be watched but does not pass the refresh emission condition |
| Remove the target annotation in this lab | Watcher uses `inventory-settings`, which does not match the business Service |
| Typo the management port in the annotation | Discovery finds targets, but management calls fail |
| Revoke watcher's permission to watch ConfigMaps | API/authorization failure; do not fix with broader write permissions |
| Block watcher access to port 9090 | HTTP route fails even though RBAC for reading sources remains valid |
| Supply an invalid banner | Refresh is delivered, yet the business target may throw an error |
| Stop the watcher while the app is running | The app can continue serving using its retained revision |

A partially failed refresh must be categorized accurately: event missed, no target found, HTTP call failed, or consumer rejected the data.

## 11. Latency, Duplicate Signals, and Availability

Refresh delay waits before sending notifications; it does not directly measure whether every volume has finished updating. If the delay is too short, the application may refresh from the stale file. If too long, reaction to changes becomes slow.

Measure the time from revision publication to acceptance by each replica, then pick an appropriate latency budget. Do not automatically retry via a Pod restart loop when new data is invalid.

Operational scenarios that need answers:

- Does restarting or reconnecting the watcher generate duplicate notifications?
- Can two controllers watching the same scope emit refreshes simultaneously?
- If a replica is missing from discovery results, who detects that it is running stale configuration?
- When a source is edited rapidly multiple times, which revision does the consumer ultimately accept?
- When the watcher recovers, what is the verification and reconciliation process for desired state?

Do not assume exactly-once processing or durable replay for every change. Refresh notifications should be idempotent under the application's contract; creating a new target must not cause uncontrolled business side effects.

A single watcher replica is a lab choice. To design for HA, verify the coordination mechanism of the exact image and test dual-controller scenarios; increasing `replicas` does not by itself prove leader election is active or duplicate notifications are eliminated.

Watcher readiness does not replace checking the refresh path to every application. Application readiness likewise does not prove the consumer accepted the new revision.

## 12. Multi-Namespace, Secrets, and Choosing Bus

### Dedicated Infrastructure Namespace

The watcher can be placed in an infrastructure namespace, but moving it involves more than changing `metadata.namespace` on the Deployment:

1. Create the ServiceAccount in the namespace where the watcher actually runs.
2. Create a Role in each data namespace that needs to be read.
3. Create a RoleBinding in the data namespace, pointing the subject to the ServiceAccount in the watcher's namespace.
4. Declare aligned reload and discovery scopes.
5. Adjust network policies across namespaces.
6. Test cases where multiple namespaces contain Services with the same name to prevent unintended target expansion.

Placing the watcher in another namespace does not automatically grant cross-namespace read permissions. For business groups with different trust boundaries, you may choose separate scoped watchers rather than a single cluster-wide reader identity.

### Watching Secrets

When Secrets are genuinely needed, add permissions, watching configuration, target labels, and the consumer's rotation contract together. Do not simply flip a flag and add `secrets` to a shared Role without evaluating the readable data scope.

Having the watcher send a notification does not cause credentials already captured inside a client or connection pool to rotate automatically. Never log Secret contents during diagnostics.

### HTTP or Spring Cloud Bus?

| Mechanism | What Must Be Prepared | What Still Must Be Verified |
| --- | --- | --- |
| HTTP | Discovery, route to each instance, management endpoint, and auth | Each consumer received and applied the revision |
| Bus | Broker, binder/profile, and application Bus connectivity | Event receiving scope, fresh data, and consumer behavior |

The 3.3 line provides Bus profiles such as `bus-amqp` and `bus-kafka`. Switching profiles does not replace deploying the broker and configuring applications to join the Bus. [Configuration Watcher: messaging implementation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html#messaging-implementation).

In the lab, DiscoveryClient runs inside the watcher to find instances to notify. The business application does not need to use DiscoveryClient or Spring Cloud LoadBalancer for the banner flow itself. Only add those features when business call paths genuinely require them.

## 13. Handover Criteria for a Watcher Deployment

A deployment is ready for handover when evidence exists for the following conditions:

| Condition | Evidence |
| --- | --- |
| Watcher independent from business apps | Separate Deployment, image, ServiceAccount, and rollout |
| Clear read scope | Namespaces, Role/RoleBinding, and permission check output |
| Source and target match | Labels, annotations, Service, and instance discovery |
| Correct management route | Host/port/path, network connectivity, and appropriate auth |
| Config reaches application | File/API source on the right Pod has the expected revision |
| Consumer applies it | Business output and revision on each replica |
| Failures are observable | Logs/alerts for API, discovery, HTTP, and validation |
| Recovery plan exists | Prior valid configuration, replica reconciliation, and redeployment procedure |

Operational artifacts should record the watcher image/digest, configuration revision, namespace, application name, and sanitized results. Do not use logs containing tokens or Secrets as evidence.

The core principle of separating the watcher is proper separation of responsibilities: the watcher coordinates notifications, the application owns how configuration is applied, and the deployment process confirms the final behavior on every replica.
