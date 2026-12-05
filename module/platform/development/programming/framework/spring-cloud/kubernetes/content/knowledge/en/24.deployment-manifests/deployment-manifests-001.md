# Minimal Deployment for a Spring Cloud Kubernetes Application

A Deployment manifest must describe which image the application runs with, which labels Kubernetes uses to identify Pods, and what conditions indicate that the application is ready. With Spring Cloud Kubernetes, it is also necessary to determine whether the application calls the Kubernetes API, which identity it uses, and which resources it needs to read.

This lesson belongs to the **Deployment Manifests** chapter of the **SPRING_CLOUD_KUBERNETES** module. We will build a small, verifiable example: the `catalog` application reads a message from a ConfigMap using Spring Cloud Kubernetes, returns the message over HTTP, and exposes health probes for Kubernetes.

After this lesson, you will be able to:

- Read the relationships among Deployment, ReplicaSet, Pod, and Service.
- Write a Deployment with consistent selector, image, environment, resources, and probes.
- Attach a ServiceAccount and configuration-reading permissions in the right namespace.
- Distinguish between running a container and having Spring Cloud Kubernetes integration actually working.
- Deploy, observe, update, and troubleshoot layer by layer.

## 1. Defining what “minimal” means

“Minimal” in this lesson means a small configuration sufficient to prove a specific integration requirement. It is neither the smallest set of YAML fields accepted by the API nor a complete production operations configuration.

Requirements of the example:

| Component | Decision |
| --- | --- |
| Workload | Stateless HTTP application, one replica for hands-on practice |
| Spring Cloud Kubernetes integration | Read ConfigMap using Fabric8 client at startup |
| Business configuration | `catalog.message` |
| API scope | ConfigMap in the `spring-cloud-lab` namespace |
| Application access | ClusterIP Service and port-forward for testing from the learning machine |
| Health monitoring | Spring Boot Actuator startup, liveness, and readiness probes |
| Configuration update | Create a new Pod via a controlled rollout |

DiscoveryClient, Secret, Spring Cloud LoadBalancer, and Configuration Watcher are other capabilities of the module. They are introduced into the architecture when corresponding requirements arise. Since the initial example only reads a ConfigMap, it does not grant extra permissions to read Secrets or discover the entire service catalog.

If an application only uses Kubernetes Service DNS and receives configuration injected by kubelet via environment variables or volumes, the application might not need to call the Kubernetes API directly. In that case, you must re-evaluate dependencies, the ServiceAccount, and API token mounting.

## 2. Preparing the application image contract

Before writing manifests, you need an image that satisfies the following conditions:

1. The application has a web server and a `GET /message` endpoint.
2. `spring-cloud-starter-kubernetes-fabric8-config` is added with a version managed by the project's compatible BOM.
3. Spring Boot Actuator is included, providing liveness/readiness health groups.
4. It uses the Config Data mechanism with `spring.config.import=kubernetes:`; the legacy bootstrap mechanism is not enabled at the same time.
5. The image starts the application in the foreground and receives environment variables passed in by Kubernetes.
6. The web server listens on an interface accessible by other Pods, not configured to bind only to `127.0.0.1`.
7. Probe endpoints are permitted according to the application's security configuration.

Do not mix the Fabric8 and Kubernetes Java Client starter families in this example. Starter selection must be consistent with how the client is configured.

An illustrative controller for the `/message` contract:

```java
package com.example.catalog;

import java.util.Map;

import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CatalogController {

    private final String message;

    public CatalogController(Environment environment) {
        this.message = environment.getRequiredProperty("catalog.message");
    }

    @GetMapping("/message")
    public Map<String, String> message() {
        return Map.of("message", message);
    }
}
```

The controller must lie within the Spring Boot application's component scan scope. `getRequiredProperty` causes bean creation to fail if the property does not exist, helping detect cases where configuration has not been loaded. To verify the configuration source, do not provide a fallback value for `catalog.message` in the image or environment.

This example reads the value once in the constructor. Editing the ConfigMap does not automatically change the `message` field.

The import mechanism is described in [Spring Cloud Kubernetes — Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

## 3. How do the resources work together?

```mermaid
flowchart TD
    D[Deployment catalog] --> R[ReplicaSet]
    R --> P[Pod catalog]
    S[Service catalog] -->|selector and targetPort| P
    P -->|uses identity| SA[ServiceAccount catalog]
    RB[RoleBinding] --> SA
    RB --> ROLE[Role to read ConfigMap]
    P -->|Kubernetes API checks permissions| CM[ConfigMap catalog]
    K[Kubelet] -->|HTTP probes| P
```

Two flows must be distinguished:

- **Startup flow:** JVM starts → Spring reads import settings → client authenticates with ServiceAccount → reads ConfigMap → creates application beans → transitions to ready state.
- **Request flow:** client calls Service → networking routes the connection to a matching Pod → application handles `/message`.

A Service does not grant Kubernetes API permissions. A RoleBinding does not create an HTTP route. Readiness does not replace verifying the business configuration value.

In the following sections, each YAML block has a filename for learners to save while practicing. All namespaced resources in the example use `spring-cloud-lab`.

## 4. Namespace, ServiceAccount, and ConfigMap read permissions

### 4.1. Namespace

File `00-namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: spring-cloud-lab
```

The Namespace creates a naming scope for the Deployment, ServiceAccount, Role, RoleBinding, ConfigMap, and Service. The Namespace itself is a cluster-scoped resource, so it has no `metadata.namespace`.

### 4.2. Identity and configuration

File `10-config-access.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog
  namespace: spring-cloud-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-config-reader
  namespace: spring-cloud-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-config-reader
  namespace: spring-cloud-lab
subjects:
  - kind: ServiceAccount
    name: catalog
    namespace: spring-cloud-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-config-reader
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog
  namespace: spring-cloud-lab
data:
  catalog.message: "Hello from catalog ConfigMap"
```

Reading the relationships:

- The Deployment will select the `catalog` ServiceAccount.
- The Role defines ConfigMap read operations within the namespace.
- The RoleBinding binds that Role to the exact ServiceAccount.
- The `catalog` ConfigMap holds a property with a string value.

`apiGroups: [""]` represents the core API group, where ConfigMaps are defined. In `roleRef`, the API group is `rbac.authorization.k8s.io` because the referenced object is a Role.

The `list` permission allows reading the list and contents of ConfigMaps in the namespace; it is not restricted solely to the object named `catalog`. The example uses `get/list` to match the namespace-based configuration reading mechanism, without enabling watch or write operations. If your version supports reading individual resources by name, you can design narrower permissions after checking how the client fetches resources. Do not add `resourceNames` to a list permission and assume the current client will still work.

How resources are read and the ability to narrow permissions depend on the Spring Cloud Kubernetes version; see [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

The application is not granted permission to read Secrets, modify ConfigMaps, or manage Deployments by this Role. Effective permissions may still be broader if the same ServiceAccount is attached to other bindings. A ServiceAccount and granting permissions are two separate steps, as described in [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

## 5. Sample Deployment

File `20-deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: spring-cloud-lab
  labels:
    app.kubernetes.io/name: catalog
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog
    spec:
      serviceAccountName: catalog
      automountServiceAccountToken: true
      containers:
        - name: app
          image: registry.example.com/training/catalog:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_APPLICATION_NAME
              value: catalog
            - name: SPRING_CONFIG_IMPORT
              value: "kubernetes:"
            - name: SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_NAME
              value: catalog
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_FAIL_FAST
              value: "true"
            - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ENABLED
              value: "false"
            - name: SERVER_PORT
              value: "8080"
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
            - name: MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE
              value: health
            - name: MANAGEMENT_HEALTH_KUBERNETES_ENABLED
              value: "false"
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1000m"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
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
```

`registry.example.com/training/catalog:1.0.0` is an illustrative address. It must be replaced with an actual built image containing the dependencies and endpoints specified in section 2. Editing YAML alone cannot add missing libraries to the image.

Assumptions of the manifest:

- Management endpoints share the same port `8080` and the default base path `/actuator`.
- The image already has JVM settings suitable for the container limit of `1Gi`.
- The cluster allows the resources, compute requests/limits, and connections to the Kubernetes API according to the environment's policies.
- No extra configuration inside the image alters the behaviors being demonstrated.

### 5.1. Selector and Pod template must match

Three places can contain labels, each with a different role:

| Location | Role in the example |
| --- | --- |
| Deployment `metadata.labels` | Labels for the Deployment object itself |
| `spec.selector.matchLabels` | Defines the set of Pods managed by the Deployment |
| `spec.template.metadata.labels` | Labels attached to newly created Pods |

Labels on the Deployment do not automatically replace labels on the Pod template. The selector must match the template's labels. With `apps/v1`, a Deployment's selector is immutable after creation; choose stable labels and avoid having two controllers manage overlapping sets of Pods. See [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Do not use the image version as a selector if that version must change on every release. You can place the version in an additional label outside the selector.

### 5.2. ServiceAccount must be in the Pod spec

The correct path is:

```text
Deployment
└── spec
    └── template
        └── spec
            ├── serviceAccountName
            └── containers
```

`serviceAccountName` is not a field of individual containers. All containers in a Pod share the Pod's ServiceAccount identity.

This lesson keeps `automountServiceAccountToken: true` because the client needs to authenticate with the Kubernetes API. You do not need to manually create a Secret holding a long-lived token. If the workload does not use the Kubernetes API, you can remove this requirement and consider disabling automount after checking which components still use the token.

### 5.3. Import settings must exist before reading the ConfigMap

`SPRING_APPLICATION_NAME`, `SPRING_CONFIG_IMPORT`, namespace, and ConfigMap name are passed into the environment. They determine how to locate the configuration source right during startup.

If the information needed to find a ConfigMap is only placed inside that ConfigMap itself, the application cannot reliably have enough information to start loading it. In the example, the values that help locate the source are clearly separated from the business property `catalog.message`.

The namespace is taken from the Pod's `metadata.namespace` via the Downward API, rather than hard-coding another copy in the environment. This mechanism does not require the application to call the API to ask for its namespace. The library's namespace resolution order is described in [Spring Cloud Kubernetes — Namespace resolution](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/namespace-resolution.html).

`fail-fast=true` causes errors loading a ConfigMap within the library's handling scope to fail startup. It does not replace checking required properties. In the example, the controller also requires `catalog.message` to exist, and the HTTP response must match the expected value.

### 5.4. Permissions and features are chosen together

`SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED=false` and `SPRING_CLOUD_KUBERNETES_DISCOVERY_ENABLED=false` clarify the scope of the example. Do not grant permissions to discover services or read Secrets just because the application name includes “Kubernetes”.

`MANAGEMENT_HEALTH_KUBERNETES_ENABLED=false` disables the Kubernetes Pod Health Contributor. The probes in this lesson use Spring Boot's liveness/readiness health groups. These two mechanisms serve different purposes; when you need Pod health/metadata information from the contributor, re-evaluate the corresponding configuration and permissions. See [Spring Cloud Kubernetes — Pod Health Indicator](https://docs.spring.io/spring-cloud-kubernetes/reference/pod-health-indicator.html).

## 6. Resources and probes make deployment status meaningful

### 6.1. Resources are a starting point for measurement

In the example:

- CPU request is `250m`, CPU limit is `1000m`.
- Memory request is `512Mi`, memory limit is `1Gi`.
- These values must be verified against actual startup and workload behavior.

The memory limit is not the heap size. Heap, metaspace, stack, native buffers, and agents must all fit within an appropriate budget. If the image uses a buildpack with a memory calculator, keep that calculator's configuration consistent with the limit.

Requests affect scheduling; limits affect how the runtime enforces boundaries. ResourceQuota or LimitRange policies in the namespace can also cause deployment requests to be rejected. See [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

### 6.2. Each probe answers a question

| Probe | Question | Behavior when failing up to threshold |
| --- | --- | --- |
| Startup | Has the application finished its monitored startup phase? | The container may be restarted |
| Liveness | Is the application process still in a state where it can continue running? | The container may be restarted |
| Readiness | Is the Pod ready to receive requests right now? | The Pod is marked unready; readiness by itself does not restart the container |

When a startup probe is configured, liveness and readiness do not start checking until the startup probe succeeds. With the illustrative parameters, the startup budget is roughly `36 × 5 = 180` seconds; adjust it according to measured startup time.

HTTP probes go directly to the Pod without routing through the Service. Setting the wrong path, port, or security rule can leave the Pod Not Ready even though the JVM is running. See [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

The paths in the manifest rely on Actuator health groups. Do not use transient API server errors or external system glitches as a reason to restart all instances via liveness. Once configuration has been loaded, an API server interruption does not by itself prove the application's JVM is broken. See [Spring Boot — Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

## 7. Service for calling the application at a stable address

File `30-service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: spring-cloud-lab
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
```

Port flow of the example:

```text
Client in namespace
    -> http://catalog:80/message
    -> Service catalog, port 80
    -> Selected Pod, named port http
    -> application listening on TCP 8080
```

`containerPort: 8080` describes the container's port; it does not force Spring Boot to listen on that port. `SERVER_PORT=8080` configures the application port. `targetPort: http` references the port named `http` in the Pod.

A Service selector matches **Pod labels**, not the Deployment name. EndpointSlices managed by Kubernetes reflect the endpoints associated with the Service; inspect the addresses, ports, and readiness conditions when troubleshooting. See [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/).

`type: ClusterIP` does not expose the application directly to the Internet. Nor is this Service type Spring Cloud LoadBalancer. Spring Cloud LoadBalancer is a client-side mechanism inside the application; it is only needed when the way the application calls services requires that capability.

## 8. Deploying in order and checking status

The commands below use PowerShell in the directory where the learner saved the four manifest files. This is a hands-on procedure on a test cluster with appropriate permissions granted.

### 8.1. Check context and create namespace

```powershell
kubectl config current-context
kubectl apply -f .\00-namespace.yaml
```

The user running `kubectl` needs permission to create the corresponding resources. The deployer's permissions are different from the Pod's ServiceAccount permissions.

### 8.2. Apply configuration and RBAC before the workload

```powershell
kubectl apply --dry-run=server -f .\10-config-access.yaml
kubectl apply -f .\10-config-access.yaml
```

The namespace must exist before running a server dry-run on namespaced resources. Dry-run does not actually create the namespace for subsequent steps.

If you are allowed to impersonate the ServiceAccount, check:

```powershell
kubectl auth can-i get configmaps/catalog -n spring-cloud-lab --as=system:serviceaccount:spring-cloud-lab:catalog
kubectl auth can-i list configmaps -n spring-cloud-lab --as=system:serviceaccount:spring-cloud-lab:catalog
kubectl auth can-i list secrets -n spring-cloud-lab --as=system:serviceaccount:spring-cloud-lab:catalog
kubectl auth can-i update configmaps -n spring-cloud-lab --as=system:serviceaccount:spring-cloud-lab:catalog
```

With the exact bindings of the example, the expected results are `yes`, `yes`, `no`, `no`. If the results are broader, inspect other bindings granting permissions to the same identity.

`--as` does not automatically grant impersonation permission to the person running the command. An error stating impersonation is not allowed is a permission issue for the operator running the check, not a conclusion about the application's permissions. See [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

### 8.3. Validate and apply Deployment and Service

```powershell
kubectl apply --dry-run=server -f .\20-deployment.yaml -f .\30-service.yaml
kubectl diff -f .\20-deployment.yaml -f .\30-service.yaml
kubectl apply -f .\20-deployment.yaml -f .\30-service.yaml
kubectl rollout status deployment/catalog -n spring-cloud-lab --timeout=300s
```

`kubectl diff` may return exit code `1` when differences exist, which is not necessarily an error. Server dry-run helps catch schema or admission rejections of the manifest; it does not prove that the image can be pulled, that the application has the right endpoint, or that the client successfully reads the ConfigMap.

The `300s` limit here is the duration the rollout status command waits for a result. It does not fix the startup probe, increase CPU, or guarantee that the Deployment will become Ready.

### 8.4. Observe the created objects

```powershell
kubectl get deployment,replicaset,pods,service -n spring-cloud-lab
kubectl get pods -n spring-cloud-lab -l app.kubernetes.io/name=catalog --show-labels
kubectl describe deployment catalog -n spring-cloud-lab
kubectl get endpointslices -n spring-cloud-lab -l kubernetes.io/service-name=catalog
```

`Running` is only the Pod's phase; also check the Ready column, restart count, and rollout status. In a single-container lesson, the initial goal is a `1/1` Ready Pod and a Deployment with an available replica.

If multiple Pods exist during a rollout, select the Pod from the right revision before reading logs. Do not assume the first Pod in a list is the newest Pod.

## 9. Verifying HTTP and the ConfigMap source

### 9.1. Calling via port-forward

```powershell
kubectl port-forward service/catalog -n spring-cloud-lab 18080:80
```

Keep this command running and open another PowerShell window:

```powershell
curl.exe -fsS http://localhost:18080/message
curl.exe -fsS http://localhost:18080/actuator/health/liveness
curl.exe -fsS http://localhost:18080/actuator/health/readiness
```

The business endpoint response must contain:

```json
{
  "message": "Hello from catalog ConfigMap"
}
```

The probe endpoints return status `UP` when the instance reaches the corresponding state. The exact message value is the direct proof for the lesson's business goal, provided no other configuration source overrides the same key.

Port-forwarding to a Service selects one Pod and creates a tunnel; it is not a full test of DNS, ClusterIP, or the actual path through Service networking. See [kubectl port-forward](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/).

If a diagnostic Pod named `diag` containing `curl` already exists in the namespace, you can also test from inside the cluster:

```powershell
kubectl exec diag -n spring-cloud-lab -- curl -fsS http://catalog/message
```

This command is only used when the diagnostic Pod has been prepared. NetworkPolicy or network policies may still restrict the call path.

### 9.2. Verifying that configuration changes require a new Pod

Edit `catalog.message` in `10-config-access.yaml`, then apply:

```powershell
kubectl apply -f .\10-config-access.yaml
```

In the current design, the Pod does not automatically roll out and the controller does not re-read the field assigned in the constructor. Create a new process to verify the new configuration:

```powershell
kubectl rollout restart deployment/catalog -n spring-cloud-lab
kubectl rollout status deployment/catalog -n spring-cloud-lab --timeout=300s
```

Restart port-forward if the old tunnel terminated or still points to the old Pod, then call `/message`. The new value should appear.

This lesson does not deploy Configuration Watcher and does not design bean refresh. Watcher is an option for dynamic update requirements; you should not expect simply creating a ConfigMap to be enough for all beans to update automatically.

## 10. Troubleshooting layer by layer

| Symptom | Layer to inspect | Evidence to read |
| --- | --- | --- |
| API rejects manifest | Schema, namespace, admission, or deployer permissions | Output of apply/dry-run and specific message |
| Pod `Pending` | Scheduling, resources, or node conditions | Pod events, requests, quota, and node conditions |
| `ImagePullBackOff` | Image, registry, and pull permissions | Events, image/tag name, imagePullSecrets |
| `CrashLoopBackOff` | Application or startup configuration | Logs from current run and `--previous` |
| `401` error calling Kubernetes API | Client authentication | ServiceAccount, token mount, endpoint, and client credentials |
| `403 Forbidden` error | Access permissions or namespace | Identity in message, resource/verb, RoleBinding |
| Timeout to Kubernetes API | Network path or endpoint | NetworkPolicy, connection configuration, and client logs |
| Missing `catalog.message` | Config Data loading or ConfigMap content | Starter in image, import, namespace, ConfigMap name, and key |
| Probe returns `404` | Endpoint or base path | Actuator, path, management port, and actual image |
| Probe returns `401/403` | Application HTTP security | Rules protecting probe endpoints |
| Pod Running but not Ready | Startup/readiness or application not yet ready | Probe events and startup logs |
| Service unreachable | Selector, endpoint, port, or network | Pod labels, EndpointSlice, targetPort, and internal connectivity |

Common commands once you have identified the Pod to investigate:

```powershell
$podName = "catalog-replace-with-actual-pod-name"

kubectl describe pod $podName -n spring-cloud-lab
kubectl logs $podName -n spring-cloud-lab -c app
kubectl logs $podName -n spring-cloud-lab -c app --previous
kubectl get pod $podName -n spring-cloud-lab -o yaml
kubectl get events -n spring-cloud-lab --sort-by=.metadata.creationTimestamp
```

`$podName` is where the learner must fill in the actual Pod name, not the Deployment name. `--previous` is only useful if that container had a prior run with saved logs.

Three easily confused mistakes:

- The `kubectl` user having permission to read a ConfigMap does not prove the Pod can read the ConfigMap with its ServiceAccount.
- Creating a ClusterIP Service does not require the application to use DiscoveryClient to register itself like an external registry outside Kubernetes.
- `imagePullSecrets` serves to pull images from a registry; it does not mean the application has permission to list Secrets via the Kubernetes API.

## 11. Changes and rollbacks have clear boundaries

When updating the image, modify the `image` field in the manifest and re-apply the Deployment. Use immutable tags or digests to identify the exact content. Overwriting an old tag in the registry does not by itself create a Pod template change; with `IfNotPresent`, nodes may also reuse the cached image.

Commands to observe revisions:

```powershell
kubectl rollout history deployment/catalog -n spring-cloud-lab
kubectl rollout status deployment/catalog -n spring-cloud-lab --timeout=300s
```

In situations where you need to revert to the previous Pod template and the revision still exists:

```powershell
kubectl rollout undo deployment/catalog -n spring-cloud-lab
kubectl rollout status deployment/catalog -n spring-cloud-lab --timeout=300s
```

Rolling back a Deployment does not restore ConfigMap contents or RBAC resources modified independently. With a ConfigMap of the same name, Pods of the older version may still read the new configuration upon startup. Therefore, configuration versioning must accompany release planning when moving toward production.

One replica makes observing the example simple, but does not provide high availability. A rolling update may temporarily create an extra Pod; sufficient resources are required, and you must not assume every scenario is zero-downtime.

## 12. Expand manifests only when features require it

| Additional requirement | What else needs to be designed |
| --- | --- |
| DiscoveryClient | Appropriate starter/client, namespace scope, discovery resources, and corresponding read permissions |
| Reading Secrets via API | Loading mechanism, permission scope, data protection, and avoiding logging values |
| Spring Cloud LoadBalancer | How the client selects instances, caching, timeouts, and relationship with Kubernetes Service |
| Configuration Watcher | Corresponding controller or deployment component, RBAC, refresh/bus call path, and refreshable bean design |
| Pod health information | Pod Health Contributor and data/permissions required for the client approach used |
| Multiple replicas | Resources for rollouts, reliable readiness, and business state independent of a single Pod |
| Access from outside the cluster | Ingress/Gateway or appropriate service exposure approach |

For example, when enabling discovery via EndpointSlice, you must consider `endpointslices` resources in the `discovery.k8s.io` API group. Do not just enable an environment variable while keeping a Role that only reads ConfigMaps and expect discovery to work. Specific requirements are described in [Spring Cloud Kubernetes — DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

You can self-assess the hands-on exercise with these questions:

- Does the Deployment selector match the Pod template and Service selector?
- Does the actual image have the dependencies, HTTP port, and endpoints committed to?
- Which ServiceAccount does the Pod use, and in which namespace does it read the ConfigMap?
- Do the current read permissions include unnecessary resources or actions?
- Does `/message` return the exact value from the ConfigMap without relying on a fallback value?
- Do the probes represent startup, liveness, and readiness according to their intended purpose?
- When the ConfigMap changes, can you determine when the new process begins using the new configuration?
- Can you distinguish port-forward results from results obtained over internal Service networking?

A clear Deployment should allow tracing from application requirements to each configuration field, from Pod identity to API permissions, and from the Ready state to actual business requests.
