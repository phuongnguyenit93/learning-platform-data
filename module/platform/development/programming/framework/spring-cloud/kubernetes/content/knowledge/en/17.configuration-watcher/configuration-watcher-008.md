# Notifying Multiple Replicas and Verifying Update Scope

In the **Configuration Watcher** chapter of the **SPRING_CLOUD_KUBERNETES** module, a log line saying "refresh sent" is not enough to conclude that the configuration reached every replica. Nor is it enough to conclude that out-of-scope applications were left untouched.

When a service runs multiple replicas, two separate properties must be verified:

- **Full coverage**: every instance within the required scope applied the right configuration within the allowed deadline.
- **Scoped precision**: notifications and effects did not spill over to unselected instances.

This lesson explains the HTTP and Bus notification paths, then builds an HTTP lab with three target replicas and one control replica. Evidence is tied to Pod UID, the revision accepted by the consumer, and processing outcomes—rather than merely counting successful requests through a Service.

After this lesson, you will be able to:

- Distinguish load-balancing a single request from broadcasting notifications to multiple instances.
- Define the desired target set independently from discovery results.
- Collect evidence from the watcher, the application, and business behavior.
- Detect both missed replicas and unexpectedly refreshed applications.
- Handle Pod replacement, partial failures, duplicate notifications, and rapid configuration changes.

## 1. One Request Through a Service Does Not Notify Every Replica

Suppose `catalog-api` has three Pods:

```text
catalog-a
catalog-b
catalog-c
```

An HTTP call to a ClusterIP/Service is normally routed to a single eligible backend; it does not automatically fan out into three calls to three Pods. A request through Spring Cloud LoadBalancer likewise picks one instance based on algorithm and current state, rather than broadcasting to the entire list.

```mermaid
flowchart TD
    R["One request to Service"] --> S["Select backend"]
    S --> A["One Pod handles it"]

    W["Configuration Watcher"] --> D["Discover instance list"]
    D --> P1["POST refresh to Pod A"]
    D --> P2["POST refresh to Pod B"]
    D --> P3["POST refresh to Pod C"]
```

A Kubernetes Service provides a single entry point to backends; to prove multiple replicas updated, inspect each in-scope backend individually. [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/).

Calling `/demo/check` through a Service 30 times and seeing all new results still does not prove the third Pod updated. Connection reuse, session affinity, or network conditions can send many requests to the same subset.

Similarly, sending a single `POST /actuator/refresh` through a Service is no substitute for per-instance notification dispatch.

## 2. The Watcher Selects Sources, Applications, and Instances in Distinct Steps

The HTTP path of Spring Cloud Kubernetes Configuration Watcher follows this chain:

```text
ConfigMap/Secret event
  -> source label and namespace condition
  -> target application name to notify
  -> DiscoveryClient finds instances
  -> resolve management host, port, path
  -> send POST
  -> application refreshes
  -> consumer applies new data
```

In this lesson's example, the source is:

```yaml
metadata:
  name: catalog-runtime
  namespace: watch-scope-lab
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "catalog-api"
```

The label opts the source into the notification flow. The annotation selects the application name; when no target list is present, watcher v3.3.3 falls back to the resource name. One annotation may hold multiple comma-separated application names. [WatcherUtil v3.3.3 source code](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/WatcherUtil.java).

The application name in the discovery flow must match the intended Service. `spring.application.name` does not create a Kubernetes Service or fix a Service selector.

Scopes to verify independently:

| Scope | Example to Confirm |
| --- | --- |
| Watched sources | Which ConfigMaps, which namespaces, which resource types |
| Mapped applications | `catalog-api`, not `billing-api` |
| Instances found by discovery | Host/port and namespace of each instance |
| Notification endpoint | Actuator port, path, auth, and network path |
| Mutable consumers | Specific runtime policy, not every property |

Discovery has options for namespaces and including unready addresses. The lab sample requires Pods to be Ready before starting; do not widen scope or include unready addresses to mask a missing-instance bug. [Spring Cloud Kubernetes: DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

In the v3.3.3 HTTP branch, the watcher calls `getInstances(appName)` and sends `POST` to the returned instances. That dispatch loop does not automatically filter by the source's namespace. Therefore, if opening discovery across multiple namespaces containing identically named Services, verify whether targets expand beyond expectations. This observation comes from the source code of the illustrated version. [HttpRefreshTrigger v3.3.3 source code](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/HttpRefreshTrigger.java).

## 3. Define the Target Set Before Observing Results

Never use "whatever instances the watcher found" as your sole definition of "which instances must be updated." If discovery misses a Pod, that mistake turns a failure into a pass.

During a test window without scaling or rollouts, define:

| Symbol | Meaning |
| --- | --- |
| `E` | Set of Pod UIDs planned to apply the change |
| `D` | Set of instances returned by discovery at dispatch time |
| `T` | Set of instances with evidence of a notification attempt |
| `H` | Set of instances returning HTTP success |
| `C` | Set of Pod UIDs proven to have consumers using the expected revision/behavior |
| `O` | Instances outside `E` with evidence of a dispatch attempt or refresh |

For three target replicas:

```text
E = {uid-a, uid-b, uid-c}
Desired revision = catalog-r2
Deadline = publication time + chosen update budget
```

The completion criterion in a stable experiment is that `E` is fully covered by `C`. The scoped-precision criterion additionally requires zero unexpected targets observed in the collected evidence.

Useful ratios:

```text
Application coverage = number of Pod UIDs in E reached / number of Pod UIDs in E
Out-of-scope targets = number of instances outside E with evidence of being affected
```

Three expected replicas with only two reaching target must be reported as `2/3`, not "100% of responding replicas."

Do not assume strict subset containment across every set. A brand-new Pod can start directly with the new configuration without ever receiving a refresh; it belongs to the applied set despite having no notification evidence.

## 4. Hierarchy of Evidence: Attempted, Refreshed, Applied

| Evidence | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| Watcher receives event | Watch path works for that event | Targets were selected accurately |
| Watcher logs a target URI | An attempt to that URI occurred | Request reached the app or succeeded |
| Application access log | Request reached the server per logs | Consumer used fresh data |
| HTTP 2xx from refresh | Endpoint completed per its contract | Every lazy target initialized cleanly |
| In-process refresh event | Scope mechanism triggered | Right revision was applied |
| Revision from consumer | Consumer holds the reported dataset | Every other business path changed too |
| Business output distinguishing old/new | Processing path used verified behavior | All other replicas match |

Refresh scope may recreate new targets on the next call. Hence a successful `POST` does not guarantee the factory for the new target is error-free. [RefreshScope source code](https://github.com/spring-cloud/spring-cloud-commons/blob/4.3.x/spring-cloud-context/src/main/java/org/springframework/cloud/context/scope/refresh/RefreshScope.java).

A strong check combines replica identity, accepted revision, and behavior distinguishing old vs. new configuration in the same response.

## 5. Lab: Three Target Replicas and One Control Application

The lab uses HTTP with watcher image `3.3.3` and a Java 17+ JVM application. Sample code targets Spring Boot 3.5.x with compatible Spring Cloud BOM 2025.0.x; lock compatible patch versions in your project.

Layout:

| Component | Replicas | Source | Role |
| --- | --- | --- | --- |
| `catalog-api` | 3 | `catalog-runtime` | Group that must receive the change |
| `billing-api` | 1 | `billing-runtime` | Unselected control group |
| `scope-watcher` | 1 | Watch API | Sends notifications |

Both applications use the same lab image with different names and ConfigMaps. The watcher is configured to watch and discover only within the `watch-scope-lab` namespace.

The sample focuses on scope verification. No broker is deployed, no Secrets are used, and neither DiscoveryClient nor Spring Cloud LoadBalancer is needed inside the business applications.

### 5.1. Consumer and Refresh Signal Inside the Application

Dependencies, with versions managed by parent/BOM:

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

File `ScopeDemoApplication.java`:

```java
package com.example.scope;

import java.util.UUID;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.cloud.context.scope.refresh.RefreshScopeRefreshedEvent;
import org.springframework.context.annotation.Bean;
import org.springframework.context.event.EventListener;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class ScopeDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(ScopeDemoApplication.class, args);
    }

    @Bean
    @RefreshScope
    BatchPolicy batchPolicy(Environment environment) {
        return new BatchPolicy(
                environment.getRequiredProperty("demo.revision"),
                environment.getRequiredProperty(
                        "demo.max-batch-size", Integer.class
                )
        );
    }

    public static class BatchPolicy {

        private final String targetId = UUID.randomUUID().toString();
        private final String revision;
        private final int maxBatchSize;

        public BatchPolicy(String revision, int maxBatchSize) {
            if (!revision.matches("[A-Za-z0-9._-]{1,48}")) {
                throw new IllegalArgumentException("invalid revision");
            }
            if (maxBatchSize < 1 || maxBatchSize > 500) {
                throw new IllegalArgumentException("invalid batch size limit");
            }
            this.revision = revision;
            this.maxBatchSize = maxBatchSize;
        }

        public PolicyView evaluate(int batchSize) {
            return new PolicyView(
                    targetId,
                    revision,
                    maxBatchSize,
                    batchSize >= 1 && batchSize <= maxBatchSize
            );
        }
    }

    public record PolicyView(
            String targetId,
            String revision,
            int maxBatchSize,
            boolean accepted
    ) {
    }

    @Component
    public static class RefreshObservations {

        private final String processId = UUID.randomUUID().toString();
        private final AtomicLong refreshEvents = new AtomicLong();

        @EventListener
        public void onRefresh(RefreshScopeRefreshedEvent event) {
            refreshEvents.incrementAndGet();
        }

        public String processId() {
            return processId;
        }

        public long refreshEvents() {
            return refreshEvents.get();
        }
    }

    @RestController
    public static class CheckController {

        private final BatchPolicy policy;
        private final RefreshObservations observations;
        private final String app;
        private final String namespace;
        private final String pod;
        private final String podUid;

        public CheckController(
                BatchPolicy policy,
                RefreshObservations observations,
                Environment environment
        ) {
            this.policy = policy;
            this.observations = observations;
            this.app = environment.getRequiredProperty(
                    "spring.application.name"
            );
            this.namespace = environment.getProperty("POD_NAMESPACE", "local");
            this.pod = environment.getProperty("POD_NAME", "local");
            this.podUid = environment.getProperty("POD_UID", "local");
        }

        @GetMapping("/demo/check")
        public CheckView check(
                @RequestParam(defaultValue = "10") int batchSize
        ) {
            PolicyView current = policy.evaluate(batchSize);
            return new CheckView(
                    app, namespace, pod, podUid,
                    observations.processId(),
                    observations.refreshEvents(),
                    current
            );
        }
    }

    public record CheckView(
            String application,
            String namespace,
            String pod,
            String podUid,
            String processId,
            long refreshEvents,
            PolicyView policy
    ) {
    }
}
```

`BatchPolicy` is a non-final target keeping a consistent snapshot per `evaluate`. The counter lives outside refresh scope so it is not reset simply when the policy refreshes.

`refreshEvents` counts in-process scope events, not every HTTP request reaching the server. It can increment from actions outside the watcher; the lab needs a test window free of competing changes.

Do not use this counter as proof the consumer accepted the revision. `policy.revision` and `policy.accepted` are what actually come from the consumer.

The refresh mechanism does not automatically update every bean or pool. The experiment picks a pure-data consumer to verify the notification path without mixing in resource-replacement concerns. [Spring Cloud Context: Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html#refresh-scope).

### 5.2. Packaged Application Configuration

File `src/main/resources/application.yaml`:

```yaml
spring:
  application:
    name: scope-demo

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

Both Deployments will override the application name via environment variables. Mandatory `demo.*` values are read from mounted files.

The lab endpoint returns public non-sensitive data, never the full `Environment` or Secrets. If Spring Security is present, configure management permissions and matching watcher authentication; the sample image does not turn Kubernetes tokens into Actuator credentials.

## 6. Source, Workload, and Watcher Manifests

The following files are prepared by the learner in the lab project. The business image is a placeholder to replace with a real image built from Section 5.

### 6.1. Namespace and Two Independent Sources

File `sources.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: watch-scope-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-runtime
  namespace: watch-scope-lab
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "catalog-api"
data:
  application.yaml: |-
    demo:
      revision: catalog-r1
      max-batch-size: 25
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: billing-runtime
  namespace: watch-scope-lab
data:
  application.yaml: |-
    demo:
      revision: billing-r1
      max-batch-size: 25
```

The `billing` source carries no notification label in the lab. More importantly, the `catalog` source maps strictly to `catalog-api`.

### 6.2. Three Catalog Replicas

File `catalog-app.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: scope-app
  namespace: watch-scope-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: watch-scope-lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      serviceAccountName: scope-app
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.test/training/scope-demo:lab
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 9090
          env:
            - name: SPRING_APPLICATION_NAME
              value: catalog-api
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: file:/etc/demo/application.yaml
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
          volumeMounts:
            - name: runtime
              mountPath: /etc/demo
              readOnly: true
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
            periodSeconds: 5
      volumes:
        - name: runtime
          configMap:
            name: catalog-runtime
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: watch-scope-lab
  annotations:
    boot.spring.io/actuator: "http://:9090/actuator"
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 8080
      targetPort: http
```

The Downward API injects Pod namespace, name, and UID into the process, letting you match results against Kubernetes inventory. [Kubernetes: exposing Pod information via environment variables](https://kubernetes.io/docs/tasks/inject-data-application/environment-variable-expose-pod-information/).

`spring.config.additional-location` adds an external configuration file; higher-precedence sources can still override values. [Spring Boot: externalized configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

Create `billing-app.yaml` from the sample's Deployment and Service objects without repeating the ServiceAccount. Replace all of the following fields:

| Field | Catalog | Billing |
| --- | --- | --- |
| Deployment and Service name | `catalog-api` | `billing-api` |
| `replicas` | 3 | 1 |
| Deployment selector, Pod label, Service selector | `app: catalog-api` | `app: billing-api` |
| `SPRING_APPLICATION_NAME` | `catalog-api` | `billing-api` |
| ConfigMap name in volume | `catalog-runtime` | `billing-runtime` |

Keep the namespace, image, mount path, ports, Downward API, ServiceAccount, and management annotation unchanged. The control app needs a working refresh endpoint; do not pick an application incapable of receiving refreshes as a control for routing precision.

### 6.3. Watcher Reading Only Within the Lab Namespace

File `watcher.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: scope-watcher
  namespace: watch-scope-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: scope-watcher-reader
  namespace: watch-scope-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps", "services", "endpoints", "pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: scope-watcher-reader
  namespace: watch-scope-lab
subjects:
  - kind: ServiceAccount
    name: scope-watcher
    namespace: watch-scope-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: scope-watcher-reader
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: scope-watcher
  namespace: watch-scope-lab
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: scope-watcher
  template:
    metadata:
      labels:
        app: scope-watcher
    spec:
      serviceAccountName: scope-watcher
      automountServiceAccountToken: true
      containers:
        - name: watcher
          image: springcloud/spring-cloud-kubernetes-configuration-watcher:3.3.3
          ports:
            - name: http
              containerPort: 8888
          env:
            - name: SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0
              value: watch-scope-lab
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
              value: watch-scope-lab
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
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
```

Image v3.3.3 enables Secret watching in its packaged config; the lab explicitly disables it and grants no Secret permissions. [Image v3.3.3 configuration](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/resources/application.yml).

A namespace-scoped Role does not replace HTTP controls. Labels do not restrict list/watch permissions by label; inspect the effective permissions of the exact ServiceAccount. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

The sample pins discovery to `Endpoints` for the illustrated release line. If your platform uses EndpointSlices, change the matching property and grant `endpointslices` in group `discovery.k8s.io`; check the exact client/image rather than changing only a Role. Discovery options are documented in [Spring Cloud Kubernetes 3.3 appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html).

The 15-second refresh delay is a lab parameter, not a guarantee the volume is already fresh. The data propagation and notification paths can finish at different times.

The lab environment must allow the watcher to reach the API server and port 9090 on Pods. Do not expose the management port publicly; when NetworkPolicy/default-deny is present, declare the needed paths and also verify HTTP authentication.

## 7. Building Inventory and Baseline Before Updating

Commands below use Bash and context `lab`; replace context with your real test cluster.

```bash
kubectl --context lab apply -f sources.yaml
kubectl --context lab apply -f catalog-app.yaml
kubectl --context lab apply -f billing-app.yaml
kubectl --context lab apply -f watcher.yaml
kubectl --context lab -n watch-scope-lab rollout status deployment/catalog-api --timeout=180s
kubectl --context lab -n watch-scope-lab rollout status deployment/billing-api --timeout=180s
kubectl --context lab -n watch-scope-lab rollout status deployment/scope-watcher --timeout=180s
```

Wait for startup/informer activity to settle, then record the baseline. Startup notifications may leave counters non-zero; measure deltas within the test window rather than demanding initial counters equal zero.

Capture inventory:

```bash
kubectl --context lab -n watch-scope-lab get pods -l app=catalog-api -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP,READY:.status.containerStatuses[0].ready,RESTARTS:.status.containerStatuses[0].restartCount'
kubectl --context lab -n watch-scope-lab get pods -l app=billing-api -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP,READY:.status.containerStatuses[0].ready,RESTARTS:.status.containerStatuses[0].restartCount'
kubectl --context lab -n watch-scope-lab get endpoints catalog-api -o yaml
```

Pod inventory must be reconciled against expected workloads and rollout status. A typo in a selector can drop a Pod from your own check; never rely on it without checking replica counts and owners.

In a steady lab, there are exactly three Ready, non-terminating catalog Pods. Record those three UIDs into `E`. Record the billing Pod UID in the control group.

A replacement Pod receives a new UID even when its name is reused. [Kubernetes: Pod lifecycle and identity](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

Read each Pod via its own port-forward. For example, run the following in separate terminals after replacing names:

```bash
kubectl --context lab -n watch-scope-lab port-forward pod/<catalog-a> 18081:8080
kubectl --context lab -n watch-scope-lab port-forward pod/<catalog-b> 18082:8080
kubectl --context lab -n watch-scope-lab port-forward pod/<catalog-c> 18083:8080
kubectl --context lab -n watch-scope-lab port-forward pod/<billing-pod> 18084:8080
```

Collect baseline outputs:

```bash
curl --fail --silent --show-error "http://localhost:18081/demo/check?batchSize=10"
curl --fail --silent --show-error "http://localhost:18082/demo/check?batchSize=10"
curl --fail --silent --show-error "http://localhost:18083/demo/check?batchSize=10"
curl --fail --silent --show-error "http://localhost:18084/demo/check?batchSize=10"
```

Catalog Pods are expected to report `catalog-r1`, limit 25, and `accepted=true`. Billing reports `billing-r1` with its own state. Save the initial `podUid`, `processId`, `targetId`, and `refreshEvents` for each Pod.

Port-forward checks the consumer on a specific Pod; it does not test the watcher's route to the management port. That route must have corresponding send/receive evidence.

## 8. Update Experiment and Completion Criteria

### 8.1. Publishing a Single Candidate

Change only `catalog-runtime` data in `sources.yaml`:

```yaml
demo:
  revision: catalog-r2
  max-batch-size: 5
```

Leave `billing-runtime` untouched. Inside the test window, perform no rollouts, scaling, or further source edits.

```bash
kubectl --context lab apply -f sources.yaml
kubectl --context lab -n watch-scope-lab get configmap catalog-runtime -o jsonpath='{.metadata.uid}{" "}{.metadata.resourceVersion}{"\n"}'
kubectl --context lab -n watch-scope-lab logs deployment/scope-watcher --since=5m
```

Record the publication timestamp and deadline. `resourceVersion` is metadata for correlating source changes; do not use it in place of a business revision or infer ordering with arithmetic comparisons.

Do not trigger a manual refresh during the automated proof step. If manual remediation is needed afterward, record its cause and outcome separately.

### 8.2. Collecting Evidence on Every Replica

Within the chosen deadline, re-query each dedicated port. With batch size 10, the new configuration must yield `accepted=false`.

| Instance | Target Revision | Target Limit | Behavior With Size 10 |
| --- | --- | --- | --- |
| Catalog A | `catalog-r2` | 5 | Rejected |
| Catalog B | `catalog-r2` | 5 | Rejected |
| Catalog C | `catalog-r2` | 5 | Rejected |
| Control Billing | `billing-r1` | 25 | Unchanged |

Compare UID/process ID to tell whether this was an update in the existing process or a new Pod/container. Compare target ID to observe target recreation.

The evidence table below is a template, not live execution results:

| Pod UID | Process ID Unchanged | Send/Receive Observed | Refresh Events Incremented | Applied Revision | Behavior Met |
| --- | --- | --- | --- | --- | --- |
| uid-a | Yes | Yes | Yes | catalog-r2 | Yes |
| uid-b | Yes | Yes | Yes | catalog-r2 | Yes |
| uid-c | Yes | Yes | Yes | catalog-r2 | Yes |
| uid-billing | Yes | None observed in window | No | billing-r1 | Unchanged |

Observations across multiple Pods are not captured atomically. Record timestamps and repeat reads as needed to confirm final state within the deadline; do not demand all replicas flip in the exact same millisecond.

### 8.3. Proving Scoped Precision Takes More Than an Unchanged Revision

Suppose the annotation was mistakenly edited to:

```yaml
spring.cloud.kubernetes.configmap.apps: "catalog-api,billing-api"
```

Billing may receive a refresh, increment its counter, and recreate its target yet still return `billing-r1` because it reads the unchanged billing file. If you look only at revision, you will miss that notifications leaked out of scope.

Therefore, on the control application, inspect:

- Did the watcher attempt a call to its IP/port?
- Did the application's access log record a refresh request?
- Did the in-process refresh counter increment?
- Did the target ID change unexpectedly?

No in-app event alone does not rule out a failed dispatch attempt before refresh ran. Conversely, an unchanged revision does not rule out that a refresh occurred.

Conclusions must state the evidence scope and time window—never claim "it is impossible to mis-route" from one finite test.

## 9. Partial Failures: Do Not Count the Discovery List as the Succeeded List

One instance may hit DNS/TLS failure, connection refused, authorization failure, timeout, or post-refresh target creation error. Other instances may have updated or failed to complete.

In the v3.3.3 HTTP code, calls are composed in a reactive stream. From that stream composition and error propagation, one error does not guarantee remaining calls continue independently to completion. Never assume durable per-replica retries exist merely because a loop iterates over the list. [HttpRefreshTrigger v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/HttpRefreshTrigger.java).

A fault test in a lab cluster with a NetworkPolicy-capable CNI:

1. Pick Catalog C while keeping the Pod Ready.
2. Add the label `test.refresh-blocked=true` to that Pod only.
3. Create the policy below.
4. Publish a new valid revision and reconcile all three replicas.

File `block-one-pod.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: block-one-management-port
  namespace: watch-scope-lab
spec:
  podSelector:
    matchLabels:
      app: catalog-api
      test.refresh-blocked: "true"
  policyTypes:
    - Ingress
  ingress:
    - ports:
        - protocol: TCP
          port: 8080
```

This policy permits ingress only on 8080 under this rule, blocking the watcher from reaching 9090 on the labeled Pod. Verify no other policy re-allows that path; NetworkPolicy allow rules are additive and require enforcement by the network plugin. [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Report the outcome as a dispatch error or non-converged state, specifying which replicas actually converged. Do not assert the exact result must be "two succeeded, one failed," because timing and reactive stream error behavior can affect other calls.

After removing the block, verify network connectivity recovered. If a refresh or rollout is needed to heal state, record it as a reconciliation/recovery action rather than proof the watcher retried successfully on its own.

An incident report should look like:

```text
expectedPods: 3
confirmedApplied: 2
desiredRevision: catalog-r3
pendingPodUids: [uid-c]
outOfScopeAttempts: 0 in collected logs
result: PARTIAL
nextAction: verify source and management route for uid-c
```

Never lower the desired replica count to 2 simply to report 100% coverage.

## 10. Pods Changing Mid-Update: Reconciling by Generation

In real environments, Pods may be replaced, restarted, or scaled while notifications are in flight.

| Churn Event | Interpretation |
| --- | --- |
| Old Pod disappears | Record end of old UID's lifecycle, identify replacement Pod |
| New Pod starts with new revision | Meets current configuration, does not prove prior-wave notification delivery |
| Container restarts under same Pod UID | Process ID/counters may change or reset |
| Unready Pod skipped by discovery | Needs a policy ensuring right config when returning to service |
| Replica count increases | Expand reconciliation set per recorded workload change |
| Rollout has old and new Pods co-existing | Evaluate compatibility across revisions during overlap |

Never use a final Pod list at the end to erase earlier error evidence. Record which UID was replaced, why, and which instance took over serving.

An operational reconciliation flow:

```text
Planned inventory at t0
  -> match results by Pod UID/process
  -> record attributed workload changes
  -> add new Pods to check
  -> confirm all serving replicas meet criteria
  -> preserve history of failures and remediations
```

The watcher is not a distributed transaction that flips the whole cluster to a new revision atomically. If the business cannot tolerate mixed revisions during transition, use coordination or a deployment strategy better suited than a plain refresh.

## 11. Duplicate Notifications and Rapid Source Changes

An HTTP refresh notification in this sample carries no full application snapshot in its body. It prompts the application to reload the source it is already reading.

Thus, if a source rapidly moves from `catalog-r2` to `catalog-r3`, handling the notification from the earlier change may still read the latest state. Do not require every replica to prove it sequentially ran every intermediate revision when the mechanism offers no such contract.

Clarify your objective:

| Objective | Required Design |
| --- | --- |
| Converge to latest config set | Revisions, deadlines, and current-state reconciliation |
| Record every step of change | Event/config audit log and matching processing contract |
| Switch at a coordinated boundary | Appropriate orchestrator or rollout mechanism |
| Retain last valid version if candidate fails | Validation and status publishing under an explicit contract |

With volumes, notifications and data are two paths with separate latencies. ConfigMap volumes update via propagation; `subPath` mounts do not receive automatic updates. [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Duplicate notifications can recreate targets even when business values did not change. Consumers must avoid uncontrolled side effects inside constructors/init hooks. Event receipt count does not need to equal 1 for a configuration update to count as successful.

A revision is an identifier for an accepted snapshot, not necessarily a monotonically comparable number. If the system must prevent downgrades or enforce ordering, build explicit versioning rules.

## 12. With Spring Cloud Bus, Delivery Changes Yet Per-Instance Proof Remains

In the Bus mechanism, the watcher emits `RefreshRemoteApplicationEvent` to a destination rather than calling HTTP directly on every Pod. The v3.3.3 branch constructs the destination from the application name via `PathDestinationFactory`. [BusRefreshTrigger source code](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/BusRefreshTrigger.java).

With Bus 4.3.x, destinations like `catalog-api:**` match service IDs sharing that prefix. Every instance needs a distinct ID; duplicate IDs across replicas can cause unexpected event handling. [Spring Cloud Bus: addressing instances](https://docs.spring.io/spring-cloud-bus/reference/4.3/spring-cloud-bus/addressing.html).

The destination factory in this line can expand an application name into a pattern matching instances. This is Bus semantics, not Kubernetes namespace filtering. [PathDestinationFactory source code](https://github.com/spring-cloud/spring-cloud-bus/blob/v4.3.2/spring-cloud-bus/src/main/java/org/springframework/cloud/bus/event/PathDestinationFactory.java).

When verifying Bus, additionally check:

- Broker, binder/profile, and connectivity of every instance.
- Actual destination and service ID of each replica.
- Environment isolation conventions when multiple environments share messaging infrastructure.
- Refresh handling signals inside the app, applied revisions, and behavior.

Do not infer from a successful broker publish or ack that business consumers received valid configuration. You still need a per-instance results table just like in the HTTP lab.

Watcher profiles like `bus-amqp` or `bus-kafka` require matching Bus infrastructure and settings. Switching the profile alone does not provision a broker or join apps to the Bus. [Configuration Watcher: HTTP and messaging](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

## 13. Verifiable Update Scope Report

An operational report should be tied to a concrete change window:

```text
changeId: <deployment pipeline operation id>
source:
  namespace: watch-scope-lab
  name: catalog-runtime
  uid: <ConfigMap uid>
  resourceVersion: <observed value>
desiredRevision: catalog-r2
targetApplications: [catalog-api]
expectedPodUids: [uid-a, uid-b, uid-c]
controlPodUids: [uid-billing]
windowStart: <start time>
deadline: <verification deadline>

confirmedAppliedPodUids: [uid-a, uid-b, uid-c]
observedOutOfScopeAttempts: []
workloadChanges: []
result: PASS
evidence: <sanitized logs and consumer outputs>
```

This is a report template, not execution output. `changeId` belongs to external pipeline tooling; do not assume the watcher image automatically sends it or a business revision in an HTTP header.

Block a passing conclusion whenever:

- Any Pod in the required set remains unconfirmed.
- An out-of-scope target appears in send/receive evidence.
- Inventory, UIDs, or processes changed without reconciliation.
- The source kept changing, making the revision under test ambiguous.
- Only HTTP 2xx or readiness exists without consumer evidence.
- A manual action interfered without being recorded separately.

At scale, inventory collection and per-instance querying can be automated with bounded timeouts, concurrency, and appropriate access rights. Avoid using unbounded Pod UIDs/UUIDs as metric labels; per-deployment logs or reports usually suit that granular data better.

A multi-replica update can only be evaluated clearly when you know who must change, who actually changed, who must remain untouched, and the evidence behind every conclusion.
