# Kubernetes Information Added to the Info Endpoint

In the **Actuator and Health** chapter of the **Spring Cloud Kubernetes** module, this lesson explains how an application exposes Pod identity via the `info` endpoint. This information helps operators know which replica a request reached, which namespace it runs in, and which ServiceAccount it uses during deployment or incident investigation.

Spring Cloud Kubernetes supports multiple capabilities: DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher. Enriching Actuator metadata is a separate capability; needing to view Pod identity does not mean you have to enable all of those capabilities.

## Objectives and Practice Scope

After this lesson, you can:

- Explain the role of the Kubernetes `InfoContributor` in the `/actuator/info` response.
- Read the Pod identity fields and recognize their limitations.
- Configure endpoint exposure, access control, and RBAC to test in a cluster.
- Distinguish deployment information from readiness/liveness signals.
- Choose between the built-in contributor or the Downward API based on the data you actually need.

The examples use a web-based Spring Boot application on port 8080 with default Actuator paths. The implementation description is anchored to **Spring Cloud Kubernetes 3.3.0, Fabric8**, suitable for studying on the Spring Boot 3.5 line with a compatible dependency set. This is a reference baseline to explain behavior, not an upgrade recommendation. If you use another release or the Kubernetes Java Client, check the documentation and source code of that exact release before relying on the JSON structure.

You need a working Spring Boot application, a container image of the application, and a test namespace. The deployment commands in this lesson are instructions for that environment, not pre-executed results.

## 1. What Questions Does the Info Endpoint Answer?

Suppose `orders-api` has three replicas. During a rolling update, some Pods run the old application version while the remaining Pods run the new version. The operations team receives an anomalous response, yet the Service name is still `orders-api`.

Instance metadata helps correlate the response with a specific Pod to locate its corresponding logs and resource description. Build or Git information, if configured separately, also helps verify which code version is running.

| Operational Question | Appropriate Information Source |
| --- | --- |
| Which instance answered the diagnostic request? | Pod metadata in `info` |
| Which application version is that instance running? | Build/Git contributor if the application includes that data |
| Is the instance ready to receive traffic? | Readiness |
| Does the process need to be restarted? | Liveness as designed by the application |
| Why did the container restart previously? | Pod status, events, and container logs |

HTTP 200 from `info` only indicates that the request to the endpoint was handled successfully. It does not test an order-creation transaction, does not confirm that the database is working, and does not guarantee that all replicas are identical.

If you call the endpoint through a Service or Ingress, the diagnostic request may land on a different Pod from the business request under investigation. When exact correlation is needed, target a selected Pod directly or use a correlation ID alongside instance metadata in your logging system.

## 2. How Does the Kubernetes InfoContributor Participate?

`InfoContributor` is an Actuator extension point. Each contributor adds a portion of data via `Info.Builder`; an application can have multiple contributors participating in a single response. The Kubernetes contributor adds the `kubernetes` branch rather than replacing the endpoint with a business controller. See the contract in [Spring Boot InfoContributor API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/info/InfoContributor.html).

~~~mermaid
flowchart LR
    Operator["Operator"] --> Endpoint["GET /actuator/info"]
    Endpoint --> Other["Other contributors if configured"]
    Endpoint --> Kube["Kubernetes InfoContributor"]
    Kube --> Utils["PodUtils"]
    Utils --> Client["Kubernetes client"]
    Client --> Pod["Read current Pod via API server"]
~~~

The diagram shows the logical data source. You should not infer that every HTTP request makes a call to the API server. The implementation may retain the Pod object it already retrieved.

In Fabric8 3.3.0, auto-configuration requires Actuator to be present and the environment to be detected as Kubernetes. The info bean is also gated by `management.info.kubernetes.enabled`. Adding the dependency to a process running outside the cluster is not enough to guarantee the `kubernetes` branch appears. These conditions can be inspected in [Fabric8ActuatorConfiguration](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-fabric8-autoconfig/src/main/java/org/springframework/cloud/kubernetes/fabric8/Fabric8ActuatorConfiguration.java) and [the Kubernetes conditional annotation](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/autoconfig/ConditionalOnKubernetesHealthIndicatorEnabled.java).

Do not force the environment configuration to look like Kubernetes just to match the example JSON. Environment detection, authentication credentials, and the ability to read the Pod are distinct conditions.

## 3. Reading the kubernetes Section in JSON

Illustrative response example from the Fabric8 contributor when it successfully retrieves the Pod:

~~~json
{
  "kubernetes": {
    "inside": true,
    "namespace": "learning",
    "podName": "orders-api-6f78bc9d45-k7q2m",
    "podIp": "10.244.2.17",
    "hostIp": "192.168.10.23",
    "serviceAccount": "orders-observer",
    "nodeName": "worker-02"
  }
}
~~~

The field names above are based on [Fabric8InfoContributor 3.3.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-fabric8-autoconfig/src/main/java/org/springframework/cloud/kubernetes/fabric8/Fabric8InfoContributor.java). This is an example from that specific implementation; do not assume every version or every client shares an immutable schema.

| Field | Pod Value Used | Important Note When Reading |
| --- | --- | --- |
| `inside` | Whether the contributor could retrieve the current Pod | Not a health check result |
| `namespace` | `metadata.namespace` | Used with the Pod name to identify the exact object |
| `podName` | `metadata.name` | Can change when a Deployment creates a new Pod |
| `podIp` | `status.podIP` | Not a stable Service address |
| `hostIp` | `status.hostIP` | Host IP recorded in the Pod status |
| `serviceAccount` | `spec.serviceAccountName` | Workload account name, not a token |
| `nodeName` | `spec.nodeName` | Helps correlate the Pod with where it runs |

The ServiceAccount name does not reveal its full effective permissions. Nor can you assume an address is reachable from a local workstation simply because it appears in the JSON.

If the Pod object cannot be retrieved, this implementation may return:

~~~json
{
  "kubernetes": {
    "inside": false
  }
}
~~~

Therefore, `inside: false` is not sufficient to conclude that the process is definitely running outside Kubernetes. Causes can also include a missing token, wrong namespace, wrong Pod name, or inability to read from the API server. Pod reading and error handling behavior can be seen in [Fabric8PodUtils](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-fabric8-autoconfig/src/main/java/org/springframework/cloud/kubernetes/fabric8/Fabric8PodUtils.java).

Conversely, a response without the `kubernetes` branch is not equivalent to `inside: false`. The contributor might not be registered, might be disabled, or might have failed before adding data.

## 4. Preparing Dependencies and Configuration

### 4.1. Use Dependencies Compatible with the Application

In a Spring Boot application that already has the web starter, you can use the following dependencies. Versions must be managed by your project's compatible Spring Boot/Spring Cloud BOM; do not arbitrarily mix individual versions.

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

The example uses a single client: Fabric8. That starter pulls in the discovery module per [the 3.3.0 starter POM](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-starter-kubernetes-fabric8/pom.xml), so you should explicitly disable discovery in this exercise. There is no need to add the `all`, config, or loadbalancer starters just to view metadata.

### 4.2. Enable the Contributor and Expose the Right Endpoint

Illustrative configuration for the application:

~~~yaml
spring:
  application:
    name: orders-api
  cloud:
    kubernetes:
      discovery:
        enabled: false

server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  info:
    kubernetes:
      enabled: true
~~~

By default, Spring Boot only exposes `health` over HTTP. The exposure property opens the access path; it does not grant HTTP authorization to callers. If you use Spring Security or a gateway, apply separate access rules for `info`. See [Spring Boot: Exposing and Securing Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.exposing).

If you change the base path, context path, or management port, the actual URL will differ from `http://localhost:8080/actuator/info`. Related properties are described in [Monitoring and Management over HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html).

### 4.3. Separate the Three Types of Switches

| Configuration | Scope of Effect |
| --- | --- |
| `management.endpoints.web.exposure.include` | Which endpoints are exposed over HTTP |
| `management.info.kubernetes.enabled` | Whether the Kubernetes contributor participates in `info` |
| `management.health.kubernetes.enabled` | Kubernetes health contributor |

For example, to keep other contributors in `info` while omitting Kubernetes metadata:

~~~yaml
management:
  info:
    kubernetes:
      enabled: false
~~~

This is the switch documented in the [Spring Cloud Kubernetes Info Contributor documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/info-contributor.html). Disabling this contributor does not automatically revoke the ServiceAccount's RBAC permissions, nor does it disable DiscoveryClient or other components.

The health switch belongs to a different contributor, documented separately in [Pod Health Indicator](https://docs.spring.io/spring-cloud-kubernetes/reference/pod-health-indicator.html). Do not use it to control `info` data.

## 5. Practicing Metadata Retrieval in a Cluster

### 5.1. Restrict Permissions to Needed Operations

Two permission flows need to be understood separately:

~~~text
Operator -> /actuator/info
    Subject to HTTP authentication/authorization and network policy

Application -> Kubernetes API -> Pod
    Subject to ServiceAccount identity and Kubernetes RBAC
~~~

Granting an operator permission to call the endpoint does not give the application permission to read the Pod. Granting RBAC to the application does not protect the endpoint from HTTP callers either.

Within the Fabric8 scope of this lesson, fetching the current Pod is a read-by-name operation. The example below grants only `get` on `pods` in the test namespace. The Role still permits reading any Pod in that namespace; this is not a mechanism that self-restricts to "only its own Pod". See the scope semantics of Role and RoleBinding in [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: learning
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-observer
  namespace: learning
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-pod-info-reader
  namespace: learning
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-pod-info-reader
  namespace: learning
subjects:
  - kind: ServiceAccount
    name: orders-observer
    namespace: learning
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-pod-info-reader
~~~

This manifest only supports metadata reading. If the application enables discovery, reads ConfigMaps/Secrets via the API, or watches resources, you must analyze the permissions required for each feature separately. Do not add those permissions merely to silence error messages from a dependency that is not actually needed.

### 5.2. Attach the ServiceAccount to the Workload

Example Deployment, assuming the image already contains the configuration from the previous section:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: learning
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-observer
      automountServiceAccountToken: true
      containers:
        - name: orders-api
          image: registry.example.com/learning/orders-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
~~~

Replace the illustrative image address with a real image before deploying. The environment variable here sets the client namespace explicitly. Attaching the ServiceAccount provides identity; the RoleBinding from the previous step grants the corresponding permissions.

Do not customize `hostname` in this experiment. Fabric8PodUtils at the selected source code baseline uses the `HOSTNAME` variable when looking up the Pod by name. If the hostname no longer matches the Pod name, review the Pod lookup mechanism before concluding RBAC is misconfigured.

The manifest enables token automounting so the client can call the API. For workloads intentionally configured without a token, consider obtaining metadata via the Downward API in the later section instead of increasing permissions by default.

### 5.3. Verify Permissions and Select the Right Pod

After applying the manifests using your deployment workflow, use PowerShell to select the Pod:

~~~powershell
kubectl -n learning rollout status deployment/orders-api

$podName = kubectl -n learning get pods -l app=orders-api -o jsonpath='{.items[0].metadata.name}'
kubectl -n learning get pod $podName -o wide

kubectl auth can-i get "pods/$podName" --namespace learning --as system:serviceaccount:learning:orders-observer
~~~

The permission check is expected to return `yes`. The user running `--as` must be allowed to impersonate that identity. If an error comes from impersonation, ask an administrator to run the check; do not interpret it as proof that the application lacks Pod-reading permissions.

Open a port-forward to the selected Pod:

~~~powershell
kubectl -n learning port-forward "pod/$podName" 18080:8080
~~~

Keep this terminal running. In another terminal, call:

~~~powershell
curl.exe -i http://localhost:18080/actuator/info
~~~

If the endpoint requires authentication, supply credentials according to your test environment's mechanism. Port-forwarding does not bypass the application's HTTP security filters.

This port-forward pins the target to a single Pod. When the Pod is replaced, select the new Pod and reopen the connection; do not assume the old tunnel follows the Deployment.

### 5.4. Cross-Check Results Against the Live Resource

Use the same Pod name and namespace:

~~~powershell
kubectl -n learning get pod $podName -o jsonpath='{.metadata.name}{"\n"}{.metadata.namespace}{"\n"}{.spec.serviceAccountName}{"\n"}{.spec.nodeName}{"\n"}{.status.podIP}{"\n"}{.status.hostIP}{"\n"}'
~~~

Verify the following relationships:

- `podName` and `namespace` match the Pod being port-forwarded.
- `serviceAccount` is `orders-observer`.
- `nodeName`, `podIp`, and `hostIp` match the Pod's data at the time of inspection.
- Other contributors, if present, still retain their own data sections.

If you replace the image while keeping the same runtime configuration, Pod information alone does not prove the artifact version. To confirm the deployed release, combine separately prepared build/Git info with the container image.

### 5.5. Test Disabling the Kubernetes Contributor

Change the application configuration to `management.info.kubernetes.enabled=false`, rebuild the artifact or update the configuration according to your deployment mechanism, and perform a rollout. Then select the new Pod and port-forward again.

Expected result: the `kubernetes` branch disappears. `info` may still return data from other contributors, or an empty object if no contributor provides data.

This exercise does not assume that editing a ConfigMap will immediately mutate the contributor bean of a running process. Configuration updates and Configuration Watcher have their own lifecycles; verify how each property is applied before relying on refresh.

## 6. Diagnosing by Observable Symptoms

| Symptom | First Area to Check |
| --- | --- |
| 404 on `/actuator/info` | Exposure, management path/port, endpoint access, and proxy routing |
| 401 or 403 when calling the endpoint | Spring Security or gateway; identify which component returned the status code |
| 200 but missing `kubernetes` | Dependencies, auto-configuration conditions, contributor flag, and logs |
| `inside: false` inside a Pod | Namespace, Pod name, token/CA, RBAC, and network path to the API server |
| Logs show API server returned 403 | Permissions of the exact ServiceAccount for the denied action and namespace |
| Metadata unchanged after editing the Pod object | Possible cached/retained data within the process |
| Different `podName` values seen through Service | Traffic may be hitting different replicas; inspect individual Pods |

A 403 error has at least two contexts: the caller is not authorized to hit Actuator, or the application is not authorized to read the Kubernetes API. Use the target URL and logs to determine which context applies before changing configuration.

Do not infer "the API server is healthy" just from a populated `kubernetes` branch. In Fabric8 3.3.0, PodUtils uses a lazy mechanism that caches a non-null result; subsequent `info` requests may reuse the previously fetched object. See [LazilyInstantiate](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/LazilyInstantiate.java). Therefore, this endpoint is neither a freshness measure of Pod status nor a real-time check of API server connectivity.

Additionally, the common contributor base class catches exceptions while fetching data and logs a warning. Consequently, a metadata retrieval error can omit the branch while the endpoint continues serving other contributors. This is the behavior in [AbstractKubernetesInfoContributor](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/AbstractKubernetesInfoContributor.java).

When health checks are needed, use the endpoints and health groups designed for that purpose. `/actuator/info` should not serve as a readiness or liveness target just because it returns HTTP success.

## 7. Choosing What Data to Publish and How to Fetch It

### 7.1. Scope of Metadata Usage

Deployment metadata aids incident investigation but also describes internal structure. A practical policy is to restrict `info` access to operations teams over controlled administrative paths while limiting fields to what is genuinely useful.

Do not place tokens, passwords, Secret values, connection strings containing credentials, or sensitive configuration contents into a custom contributor. Do not assume data contributed by the application itself to `info` will be automatically sanitized like other configuration endpoints.

If downstream consumers need a long-lived data contract, define an application-owned schema instead of depending on the entire JSON output of a library implementation.

### 7.2. When You Only Need Pod Identity: Downward API

If you only need the Pod name and namespace, you can let the kubelet inject both values into environment variables. The application does not have to call the API server itself to obtain those two fields. Mapping via `fieldRef` is described in [Kubernetes Downward API via Environment Variables](https://kubernetes.io/docs/tasks/inject-data-application/environment-variable-expose-pod-information/).

The `env` section in the container:

~~~yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
~~~

In the application, create a contributor with its own branch. Place the class in a package scanned by Spring Boot:

~~~java
package com.example.orders;

import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.boot.actuate.info.Info;
import org.springframework.boot.actuate.info.InfoContributor;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class WorkloadInfoContributor implements InfoContributor {

    private final Environment environment;

    public WorkloadInfoContributor(Environment environment) {
        this.environment = environment;
    }

    @Override
    public void contribute(Info.Builder builder) {
        Map<String, Object> details = new LinkedHashMap<>();
        addIfPresent(details, "podName", "POD_NAME");
        addIfPresent(details, "namespace", "POD_NAMESPACE");

        if (!details.isEmpty()) {
            builder.withDetail("workload", details);
        }
    }

    private void addIfPresent(
            Map<String, Object> details, String key, String property) {
        String value = environment.getProperty(property);
        if (value != null && !value.isBlank()) {
            details.put(key, value);
        }
    }
}
~~~

Example output:

~~~json
{
  "workload": {
    "podName": "orders-api-6f78bc9d45-k7q2m",
    "namespace": "learning"
  }
}
~~~

The `workload` branch clearly separates application-contributed data. When running locally without the environment variables, the class omits those fields. Implementing `InfoContributor` directly does not automatically wire up a `management.info.workload.enabled` switch; to provide a custom toggle, the application must define a bean registration condition.

If you choose this approach to completely replace the Kubernetes contributor, you can disable the built-in contributor and you do not need Spring Cloud Kubernetes solely to publish these two values. Removing the token or RBAC is only appropriate when no other component in the workload needs to call the API server. Disabling `info` alone is not sufficient to conclude that all permissions can be revoked.

Environment variables from the Downward API are populated at container startup; do not treat them as a resource watch channel. The example also does not emulate the `inside` flag, health status, or replica list.

### 7.3. Deciding Based on Deployment Needs

| Need | Suitable Choice |
| --- | --- |
| Already using the client and need Pod metadata via the built-in contributor | Enable the Kubernetes contributor and grant required read permissions |
| Only need Pod name and namespace, want to reduce API dependency | Downward API and a small application-owned contributor |
| Need to know each replica's code version during a rollout | Add a build/Git source and cross-reference Pod metadata |
| Need to decide whether to accept traffic or restart | Design readiness/liveness probes; do not use `info` |
| Need to watch ConfigMap/Secret changes | Choose a dedicated config/Watcher mechanism and analyze its RBAC |

## 8. Practice Exercises

1. Access a Pod directly via port-forward, record its namespace, Pod name, and ServiceAccount, and cross-check with `kubectl get pod`.
2. Trigger a rollout in the test environment and select the new Pod. Explain why the Service name can stay the same while `podName` changes.
3. Disable the Kubernetes contributor and verify that the data branch disappears once the process uses the new configuration. Distinguish this result from a 404 on the entire endpoint.
4. Examine an `inside: false` response. Name at least three causes to check before concluding the application is running outside the cluster.
5. For an application that only needs the Pod name and namespace, explain choosing the Downward API and the conditions you must verify before removing API server permissions.

You have mastered this lesson when you can identify the exact instance from metadata, pinpoint the source and limitations of the data, and choose a level of Kubernetes integration proportionate to the application's needs. A useful `info` response should aid deployment traceability without being misused as a health verdict.
