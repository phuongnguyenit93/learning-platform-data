# Deploying Watcher and Verifying Updates Across All Replicas

In this **Comprehensive Hands-On Project** for the **SPRING_CLOUD_KUBERNETES** module, you will deploy Spring Cloud Kubernetes Configuration Watcher and verify that a ConfigMap change reaches all three replicas of an application.

The outcome to prove is: every running Pod returns the new configuration version, Pod UIDs and process identifiers remain unchanged, and restart counts do not increase. A single log line saying "refresh sent" or a few requests through a Service is insufficient to conclude all replicas updated.

This lesson uses the **HTTP refresh** mechanism and requires no message broker. The application reads the ConfigMap via the API to isolate volume update propagation delays. The manifests and scripts below are hands-on material, not results already executed on your cluster.

## 1. Preparing the Environment and Scope

The demo stack is pinned to Spring Cloud Kubernetes/Watcher **3.3.3**. The application uses Java 17 or higher, Spring Boot 3.5.x, and a compatible Spring Cloud BOM from the 2025.0.x line; BOM 2025.0.3 includes Kubernetes 3.3.3. Record the actual resolved Boot patch, BOM, and image digest to reproduce results. [Spring Cloud 2025.0.3 Release Notes](https://github.com/spring-cloud/spring-cloud-release/wiki/Spring-Cloud-2025.0-Release-Notes/da235e57370c0eb323cee9c6bb0acf56ffd78d22)

Prerequisites:

- A test cluster, dedicated namespace `watcher-lab`, and `kubectl`.
- Bash 4 or higher, `jq`, and permissions to manage resources in the learning namespace.
- Java/container build tools and a registry or image-loading mechanism for the cluster.
- A CNI that enforces NetworkPolicy to restrict the management port in this lab.
- Operator permissions to read Pods and use Pod proxy for per-replica verification.

The files mentioned below are created by you in your hands-on project. The image `registry.example.com/learning/orders-api:watcher-lab` is a placeholder name you must replace with an image you built and your cluster can pull.

This lab contains only dummy data. Never put real Secrets into this namespace: Watcher 3.3.3 enables Secret watching by default, so the sample Watcher Role grants read/watch permissions on Secrets inside the learning namespace.

## 2. Understanding the Flow to Observe

```mermaid
flowchart LR
    C["ConfigMap orders-live"] --> W["Configuration Watcher"]
    K["Kubernetes Services / Endpoints / Pods"] --> D["DiscoveryClient in Watcher"]
    D --> W
    W -->|"POST Pod A:9090/actuator/refresh"| A["Replica A"]
    W -->|"POST Pod B:9090/actuator/refresh"| B["Replica B"]
    W -->|"POST Pod C:9090/actuator/refresh"| P["Replica C"]
    A --> RA["GET /snapshot: UID, processId, v2"]
    B --> RB["GET /snapshot: UID, processId, v2"]
    P --> RC["GET /snapshot: UID, processId, v2"]
```

In HTTP mode, Watcher discovers application instances via DiscoveryClient and sends a request to each instance. It does not merely send one call to the Service and hope load balancing reaches every Pod.

Identifiers in this lesson are intentionally kept distinct:

| Component | Value |
| --- | --- |
| Namespace | `watcher-lab` |
| Spring application and Service name | `orders-api` |
| ConfigMap holding data | `orders-live` |
| Annotation targeting destination app | `spring.cloud.kubernetes.configmap.apps: orders-api` |
| Application port | `8080` |
| Management port | `9090` |
| Replicas | `3` |

Event-triggering source labels, application-targeting annotations, and Service selectors serve different roles. A ConfigMap's name does not automatically become the target application name without proper mapping. [Watcher routing and HTTP implementation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html)

## 3. Preparing an Application with Observable Refresh

The application needs Spring MVC, Actuator, and `spring-cloud-starter-kubernetes-fabric8-config`, managed by the BOM. You do not need DiscoveryClient or Spring Cloud LoadBalancer starters in the target application merely to receive refreshes; Watcher performs discovery externally.

### 3.1. Bean Holding Recreated Configuration

Create the following class in your application package:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class LiveMessage {

    private final String version;
    private final String message;

    public LiveMessage(
        @Value("${lab.version:missing}") String version,
        @Value("${lab.message:missing}") String message
    ) {
        this.version = version;
        this.message = message;
    }

    public View current() {
        return new View(version, message);
    }

    public record View(String version, String message) {
    }
}
```

`LiveMessage` is not declared `final` so the refresh-scope class proxy works. The `View` DTO is a response record, not a `@ConfigurationProperties` record needing refresh.

Spring Cloud invalidates the cached instance in refresh scope; the next call creates a new instance with the updated configuration. This is why you should not store configuration values in an ordinary singleton and expect them to update automatically. [Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html#_refresh_scope)

### 3.2. Endpoint Returning Configuration with Replica Identity

```java
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SnapshotController {

    private final LiveMessage liveMessage;
    private final String podName;
    private final String podUid;
    private final String processId = UUID.randomUUID().toString();

    public SnapshotController(
        LiveMessage liveMessage,
        @Value("${POD_NAME:local}") String podName,
        @Value("${POD_UID:local}") String podUid
    ) {
        this.liveMessage = liveMessage;
        this.podName = podName;
        this.podUid = podUid;
    }

    @GetMapping("/snapshot")
    public Snapshot snapshot() {
        LiveMessage.View view = liveMessage.current();
        return new Snapshot(
            podName, podUid, processId, view.version(), view.message()
        );
    }

    public record Snapshot(
        String podName,
        String podUid,
        String processId,
        String version,
        String message
    ) {
    }
}
```

Place both classes in the same package or under a package scanned by the `@SpringBootApplication` class. If creating a new project, a minimal main class is:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class WatcherLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(WatcherLabApplication.class, args);
    }
}
```

The controller is an ordinary singleton; refreshing `LiveMessage` does not regenerate `processId`. Thus, `processId` catches cases where new configuration appeared due to a process restart.

This endpoint only exposes dummy data for this exercise. Never turn it into an endpoint dumping all configuration or Secrets in a real application.

### 3.3. Application Configuration

Put in `application.yaml`:

```yaml
server:
  port: 8080

spring:
  application:
    name: orders-api
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: true
        enable-api: true
        name: orders-live
        namespace: watcher-lab
        include-profile-specific-sources: false
        fail-fast: true
        retry:
          enabled: false
      secrets:
        enabled: false

management:
  server:
    port: 9090
  endpoints:
    web:
      exposure:
        include: health,refresh
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
```

The sample uses Config Data and does not enable legacy bootstrap. Do not declare `lab.version` or `lab.message` as environment variables, because a higher-precedence source would prevent ConfigMap updates from taking effect. [Kubernetes PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html)

The additional probes `/livez` and `/readyz` are exposed on application port 8080; the main Actuator endpoints listen on 9090. [Probes on application port](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes)

This minimal lab omits Spring Security; refresh is restricted by a dedicated port and NetworkPolicy inside the learning namespace. Do not create a public Ingress or Service for port 9090. For applications with HTTP auth/CSRF protection, you must design corresponding credentials and Watcher call capabilities; this sample does not bypass those protections.

Build the application using your project workflow, build the container image, and push it to a registry or load it into the cluster before applying the Deployment.

## 4. Creating ConfigMap and Dedicated RBAC per Component

The manifests in this lesson can be saved into files matching the illustrative names in the `apply` commands.

### 4.1. Source ConfigMap: configmap.yaml

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-live
  namespace: watcher-lab
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "orders-api"
data:
  lab.version: "v1"
  lab.message: "Hello from v1"
```

Both data fields will be updated in the same patch command to represent one logical version. This is an observation convention for this lesson; do not use the API server's `resourceVersion` as a business version inside beans.

### 4.2. ServiceAccount, Role, and RoleBinding: rbac.yaml

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: watcher-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: watcher-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-config-reader
  namespace: watcher-lab
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: watcher-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-config-reader
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: configuration-watcher
  namespace: watcher-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configuration-watcher-reader
  namespace: watcher-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps", "secrets", "pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: configuration-watcher-reader
  namespace: watcher-lab
subjects:
  - kind: ServiceAccount
    name: configuration-watcher
    namespace: watcher-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: configuration-watcher-reader
```

The application only needs to read its source; Watcher needs to watch sources and discover instances. Do not share a single ServiceAccount, which blurs permission boundaries.

The Watcher 3.3.3 image enables Secret watching in its packaged configuration, so the sample Role retains corresponding permissions in a namespace holding only dummy data. `list/watch secrets` can return Secret payloads, not just metadata. To remove this permission, you must explicitly disable Secret watching and verify the actual image; disabling Secret PropertySource in the target application does not disable Secret watching in Watcher. [Packaged configuration of Watcher 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/resources/application.yml)

This lesson uses the 3.3 branch's default `Endpoints`-based discovery. If switching to EndpointSlices, enable the corresponding setting and grant permissions on `discovery.k8s.io/endpointslices`; do not edit the Role while forgetting the client mode. [DiscoveryClient and EndpointSlices](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html)

## 5. Deploying Three Replicas and the Service

Save as `application-deployment.yaml`, replacing the image with yours:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: watcher-lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        refresh-enabled: "true"
    spec:
      serviceAccountName: orders-api
      containers:
        - name: app
          image: registry.example.com/learning/orders-api:watcher-lab
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 9090
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 2
            failureThreshold: 60
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: watcher-lab
  annotations:
    boot.spring.io/actuator: "http://:9090/actuator"
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 8080
      targetPort: http
```

The Downward API injects Pod name and UID for the observation endpoint. [Expose Pod Information to Containers Through Environment Variables](https://kubernetes.io/docs/tasks/inject-data-application/environment-variable-expose-pod-information/)

The Service selects all three replicas via the `app` label; the `refresh-enabled` label is used specifically by the NetworkPolicy in the next section. The `boot.spring.io/actuator` annotation tells Watcher to target management port 9090 instead of the Service's HTTP port 8080.

An application without DiscoveryClient enabled can still be discovered by Watcher via Service/Endpoints resources. You also do not need a separate management Service just for Watcher to call Pods.

## 6. Restricting the Management Port with NetworkPolicy

Save as `network-policy.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-http
  namespace: watcher-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes: ["Ingress"]
  ingress:
    - ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-refresh-from-watcher
  namespace: watcher-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
      refresh-enabled: "true"
  policyTypes: ["Ingress"]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: configuration-watcher
      ports:
        - protocol: TCP
          port: 9090
```

The first policy allows ingress on application port 8080, including the observation endpoint and probes. The second policy allows same-namespace Watcher Pods to reach port 9090 on replicas carrying the matching label.

NetworkPolicies are additive across all policies selecting a Pod; adding a "deny" policy does not override another allow rule. The CNI must enforce policies, and you should verify no other policy grants unintended access. [NetworkPolicy semantics](https://kubernetes.io/docs/concepts/services-networking/network-policies/)

Labels granting management access must remain under operator control; a user permitted to freely create or edit Pods in the namespace cannot be treated as completely untrusted in this simple design.

## 7. Deploying Configuration Watcher

Save as `watcher-deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: configuration-watcher
  namespace: watcher-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: configuration-watcher
  template:
    metadata:
      labels:
        app: configuration-watcher
    spec:
      serviceAccountName: configuration-watcher
      containers:
        - name: watcher
          image: springcloud/spring-cloud-kubernetes-configuration-watcher:3.3.3
          ports:
            - name: management
              containerPort: 8888
          env:
            - name: SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE
              value: watcher-lab
            - name: SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0
              value: watcher-lab
            - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
              value: "1000"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
            periodSeconds: 2
            failureThreshold: 60
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
            periodSeconds: 3
```

Do not enable the `bus-amqp` or `bus-kafka` profiles because this lesson uses HTTP. One Watcher suffices for this exercise; do not assume scaling Watcher replicas automatically provides exactly-once processing.

`REFRESHDELAY=1000` sets a 1000 ms delay before dispatching events, not a guarantee that all replicas converge within one second. With mounted sources, you must also account for volume projection delay; this lesson reads via the API to eliminate one variable.

Apply the resources using Bash in your manifests directory:

```bash
kubectl create namespace watcher-lab
kubectl apply -f configmap.yaml
kubectl apply -f rbac.yaml
kubectl apply -f network-policy.yaml
kubectl apply -f application-deployment.yaml
kubectl rollout status deployment/orders-api -n watcher-lab --timeout=180s
kubectl apply -f watcher-deployment.yaml
kubectl rollout status deployment/configuration-watcher -n watcher-lab --timeout=180s
```

If the namespace already exists, skip the namespace creation command. Do not place the business ConfigMap and Watcher Pod in different namespaces while keeping the example's RBAC or discovery configuration unchanged.

Verify:

```bash
kubectl get pods -n watcher-lab -o wide
kubectl get service orders-api -n watcher-lab
kubectl get endpoints orders-api -n watcher-lab
kubectl logs deployment/configuration-watcher -n watcher-lab -c watcher --tail=100
```

You should see three Ready application replicas, one Ready Watcher, and matching target addresses in discovery. A Service resource describes a set of backends; a single call through the Service does not prove the entire set is covered. [Services and backends](https://kubernetes.io/docs/concepts/services-networking/service/)

## 8. Checking Permissions Before Mutating Data

If the operator has impersonation permissions, run at minimum:

```bash
kubectl auth can-i list configmaps -n watcher-lab --as=system:serviceaccount:watcher-lab:orders-api
kubectl auth can-i list secrets -n watcher-lab --as=system:serviceaccount:watcher-lab:orders-api

kubectl auth can-i watch configmaps -n watcher-lab --as=system:serviceaccount:watcher-lab:configuration-watcher
kubectl auth can-i list services -n watcher-lab --as=system:serviceaccount:watcher-lab:configuration-watcher
kubectl auth can-i list endpoints -n watcher-lab --as=system:serviceaccount:watcher-lab:configuration-watcher
```

Per the sample Role, the application can read ConfigMaps but cannot read the Secret API; Watcher holds the permissions listed above. Also check `pods`, `secrets`, and other verbs if client logs indicate they are used.

If permissions are granted via groups, evaluate the ServiceAccount's groups as well. An operator lacking impersonation permissions is not proof that the application is properly restricted by policy. [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/)

The script below reads the application endpoint through Pod proxy using the operator's identity. Check the operator's permission:

```bash
kubectl auth can-i get pods --subresource=proxy -n watcher-lab
```

The proxy path is for gathering evidence; it does not substitute for testing Watcher's network path to port 9090.

## 9. Verifying Each Pod Directly Without Letting Restarts Mask Results

Run the following Bash script in a single session. It keeps variables in memory, snapshots the Pod set before updating, confirms v1, patches to v2, and waits until every Pod returns v2.

```bash
set -u

NS=watcher-lab
SELECTOR=app=orders-api
EXPECTED_REPLICAS=3

inventory() {
  jq -cS '
    [.items[]
      | select(.metadata.deletionTimestamp == null)
      | {
          name: .metadata.name,
          uid: .metadata.uid,
          containers: (
            [.status.containerStatuses[]?
              | {
                  name: .name,
                  restarts: .restartCount,
                  startedAt: .state.running.startedAt
                }]
            | sort_by(.name)
          )
        }]
    | sort_by(.name)
  '
}

PODS_JSON=$(kubectl get pods -n "$NS" -l "$SELECTOR" -o json) || exit 1
BASELINE=$(printf '%s' "$PODS_JSON" | inventory) || exit 1

if [ "$(printf '%s' "$BASELINE" | jq 'length')" -ne "$EXPECTED_REPLICAS" ]; then
  echo "FAIL: initial Pod set does not have exactly three replicas"
  exit 1
fi

if ! printf '%s' "$PODS_JSON" | jq -e '
  all(.items[];
    .metadata.deletionTimestamp == null
    and any(.status.conditions[]?; .type == "Ready" and .status == "True")
  )
' >/dev/null; then
  echo "FAIL: not all Pods are Ready to capture initial baseline"
  exit 1
fi

declare -A PROCESS_IDS

verify_all() {
  local expected_version=$1
  local expected_message=$2
  local pods_json current failed name uid body process_id
  failed=0

  pods_json=$(kubectl get pods -n "$NS" -l "$SELECTOR" -o json) || return 2
  current=$(printf '%s' "$pods_json" | inventory) || return 2

  if [ "$current" != "$BASELINE" ]; then
    echo "FAIL: Pod set, UID, start time, or restartCount changed"
    return 2
  fi

  if ! printf '%s' "$pods_json" | jq -e '
    all(.items[];
      any(.status.conditions[]?; .type == "Ready" and .status == "True")
    )
  ' >/dev/null; then
    echo "WAIT: a replica is not Ready yet"
    return 1
  fi

  while IFS=$'\t' read -r name uid; do
    if ! body=$(kubectl --request-timeout=5s get --raw "/api/v1/namespaces/$NS/pods/${name}:8080/proxy/snapshot"); then
      echo "WAIT: unable to read $name yet"
      failed=1
      continue
    fi

    if ! printf '%s' "$body" | jq -e       --arg name "$name"       --arg uid "$uid"       --arg version "$expected_version"       --arg message "$expected_message" '
        .podName == $name
        and .podUid == $uid
        and .version == $version
        and .message == $message
        and (.processId | type == "string" and length > 0)
      ' >/dev/null; then
      printf 'WAIT: %s has not returned %s yet\n' "$name" "$expected_version"
      failed=1
      continue
    fi

    process_id=$(printf '%s' "$body" | jq -r '.processId')
    if [ -z "${PROCESS_IDS[$name]+present}" ]; then
      PROCESS_IDS[$name]=$process_id
    elif [ "${PROCESS_IDS[$name]}" != "$process_id" ]; then
      echo "FAIL: processId of $name changed"
      return 2
    fi

    printf 'PASS %s\t%s\t%s\t%s\n'       "$name" "$uid" "$process_id" "$expected_version"
  done < <(printf '%s' "$BASELINE" | jq -r '.[] | [.name, .uid] | @tsv')

  return "$failed"
}

if ! verify_all v1 "Hello from v1"; then
  echo "FAIL: could not confirm v1 across the entire initial set"
  exit 1
fi

kubectl patch configmap orders-live -n "$NS" --type merge   -p '{"data":{"lab.version":"v2","lab.message":"Hello from v2"}}' || exit 1

deadline=$((SECONDS + 90))
while true; do
  if verify_all v2 "Hello from v2"; then
    echo "PASS: all replicas converged to v2 without restarts or Pod replacement"
    break
  else
    result=$?
  fi

  if [ "$result" -eq 2 ]; then
    echo "FAIL: comparison baseline is no longer valid"
    exit 1
  fi

  if [ "$SECONDS" -ge "$deadline" ]; then
    echo "FAIL: timed out waiting for all replicas to receive v2"
    exit 1
  fi

  sleep 2
done
```

The script requires Bash, not PowerShell or `sh`. API calls have timeouts; loop termination also depends on the duration of in-flight requests.

Key points to read in the output:

- Every full PASS iteration shows three distinct Pod names.
- Each Pod's response matches the UID retrieved from Kubernetes.
- `version` and `message` match the same logical version.
- `processId`, UID, and restart info remain unchanged.
- An old Pod disappearing must not be treated as "updated"; the script halts to preserve a clearly scoped test.

During the test, keep replicas fixed, do not trigger rollouts, and do not enable an HPA that alters the Pod set. If infrastructure disruption or a concurrent rollout occurs, record the test as interrupted; never silently replace the target set with new Pods.

Expected output, shown only to illustrate format:

```text
PASS orders-api-...-aaa  <uid-a>  <process-a>  v2
PASS orders-api-...-bbb  <uid-b>  <process-b>  v2
PASS orders-api-...-ccc  <uid-c>  <process-c>  v2
PASS: all replicas converged to v2 without restarts or Pod replacement
```

This verifies convergence within an observation window, not proof that all Pods switch at the exact same instant. During the transition, some Pods may return v1 while others already return v2.

## 10. Injecting Failures to Prove Verification Catches Missed Replicas

Execute this only after v2 has converged and no previous update is still in progress.

### 10.1. Blocking Refresh to One Replica

Pick an actual Pod from the list:

```bash
kubectl get pods -n watcher-lab -l app=orders-api
TARGET_POD=orders-api-xxxxxxxxxx-yyyyy

kubectl label pod "$TARGET_POD" -n watcher-lab refresh-enabled=false --overwrite

kubectl patch configmap orders-live -n watcher-lab --type merge   -p '{"data":{"lab.version":"v3","lab.message":"Hello from v3"}}'
```

Replace the placeholder name with your chosen Pod. The port 8080 policy still applies, so `/snapshot` remains readable; the port 9090 policy no longer selects that Pod.

Run `verify_all v3 "Hello from v3"` inside the Bash session holding the baseline to observe. When the CNI enforces policies properly and no other rule opens port 9090, expect the replicas that receive refresh to move to v3 while the blocked replica stays on v2. Watcher logs may report a timeout or connection error to that target.

Do not claim the remaining replicas definitely updated solely from send logs: read each Pod's response. If all Pods still receive v3, inspect the CNI, other policies, the actual management path, or whether processes updated outside the test.

Restore the label and create a new change:

```bash
kubectl label pod "$TARGET_POD" -n watcher-lab refresh-enabled=true --overwrite

kubectl patch configmap orders-live -n watcher-lab --type merge   -p '{"data":{"lab.version":"v4","lab.message":"Hello from v4"}}'
```

Re-run full verification with v4. Do not assume reopening the network path automatically replays missed events; a fresh patch establishes a clean verification checkpoint.

### 10.2. Removing the Trigger Label from the ConfigMap

Another test is to remove the `spring.cloud.kubernetes.config` label and then update data to a new test version. The application can still read new data if refreshed via another path, but Watcher is not expected to emit notifications under this lesson's label rules.

Confirm all replicas keep the old version during the observation window; then restore the label and change to a subsequent version to re-verify. Keep checkpoints separate and do not run concurrently with the network-blocking test.

### 10.3. Misconfiguring the Updatable Bean

You can remove `@RefreshScope` from `LiveMessage` in a separate test image and repeat the exercise. Then distinguish:

- Refresh requests reached the application.
- `Environment` may have reloaded.
- The singleton bean holding constructor values still returns old data.

This scenario shows that HTTP 200 does not prove business behavior is using the new configuration.

## 11. Diagnosing by Stage

| Evidence | Stage to Check |
| --- | --- |
| Watcher receives 403 from API server | Watcher's ServiceAccount, resources/verbs, namespace, and RoleBinding |
| No notification after patch | Watched namespace, source label, filters, and whether data actually changed |
| Watcher finds no instances | Apps annotation, Service name, selector, Endpoints, and Ready status |
| Refresh hits 8080 or wrong path | Actuator annotation or Watcher port/path configuration |
| Timeout to one replica | Pod IP, port 9090, NetworkPolicy, and connectivity from Watcher |
| HTTP 401/403 from application | Management endpoint auth mechanism, roles, and CSRF |
| HTTP 404 | Whether endpoint is enabled/exposed, actual path, and port |
| HTTP 200 but snapshot still stale | Effective source, refresh-scope bean, and whether new data loaded |
| Only some Service responses show v2 | Lacks per-replica proof |
| v2 appears with new UID/processId | Restart or Pod replacement occurred; in-place refresh not proven |

When DEBUG logging is needed, scope it to Watcher loggers documented for your version and use only dummy data. Revert temporary log settings once evidence is collected.

If switching this exercise to mounted ConfigMaps/Secrets, add checks for file update propagation time, avoid `subPath` if automatic updates are needed, and tune the refresh delay for your cluster. File updates alone do not guarantee beans have rebound. [Updating mounted ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically)

Do not treat refresh as a universal solution for all configuration: changing server ports, non-refreshable resources, or certain pool credentials may require a dedicated rollout workflow.

## 12. Submission Evidence and Environment Restoration

Minimum report contents:

| Item | Evidence to Save |
| --- | --- |
| Lab versions | Boot, BOM, Watcher image tag/digest, application image |
| Initial baseline | Three Pod names, UIDs, processIds, restartCounts, v1 |
| Successful update | Patch timestamp, logical version, per-Pod results |
| Single-replica failure case | Blocked Pod, replica states, Watcher errors |
| Recovery run | Restored label, new version, convergence across all three replicas |
| Conclusion scope | Whether in-place refresh passed or test was invalidated by restart/rollout |

Do not treat `kubectl rollout status` or Watcher Ready as proof that configuration synchronized. Do not edit the Deployment during the test and rely on a restart to satisfy expectations.

After practicing, restore modified labels, stop any port-forwards, and delete only the resources created in the learning namespace using their corresponding manifests. Only delete the entire namespace if it was created solely for this exercise and holds no resources to preserve.

The lab passes when all three replicas in the captured set receive the same new configuration version while remaining the exact same Pods and processes, permissions are separated by role, the refresh port is properly restricted, and the failure test proves your check detects an un-updated replica.
