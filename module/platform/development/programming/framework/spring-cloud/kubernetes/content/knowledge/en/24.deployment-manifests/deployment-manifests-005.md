# Labels, Annotations, and Pod Data via the Downward API

A Spring application running in Kubernetes often needs to know which namespace it is in, which release it belongs to, and which Pod produced a log line. These values should not be hard-coded into the image, because the same image can run across multiple namespaces and multiple replicas.

Kubernetes provides labels, annotations, and the Downward API to connect deployment metadata to the application process. This lesson belongs to the **Deployment Manifests** chapter of the **SPRING_CLOUD_KUBERNETES** module, focusing on how to choose metadata, place it correctly in a Deployment, and bring Pod data into Spring without requiring the application to query the Kubernetes API itself.

After this lesson, you will be able to:

- Distinguish labels used for grouping and object selection from annotations used for supplemental information.
- Distinguish Deployment metadata from metadata of Pods created from the template.
- Use `fieldRef` and `resourceFieldRef` to pass data via environment variables or volumes.
- Explain why environment variables and files behave differently on updates.
- Combine metadata with Spring Cloud Kubernetes namespaces, discovery, logging, and operational diagnostics.

## 1. Labels and annotations serve two different needs

| Criterion | Labels | Annotations |
| --- | --- | --- |
| Primary purpose | Identifying attributes for organizing, grouping, and selecting resources | Storing supplemental information for operators, tools, or controllers |
| Examples | App name, instance, component, environment, version | Owning team, build ID, description, controller-specific parameters |
| Used in label selectors | Yes | No |
| Values | Strings following label character and length rules | Strings that may contain spaces, Unicode, or structured data |
| Automatically create business behavior | No; requires a component consuming the label | No; requires a component understanding the annotation |

Example:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/instance: catalog-demo
    app.kubernetes.io/version: "1.0.0"
    app.kubernetes.io/component: backend
    platform.example.com/environment: lab
  annotations:
    platform.example.com/owner: "Platform team"
    platform.example.com/build-id: "build-0042"
```

The `app.kubernetes.io/version` label helps tools identify the version, but does not swap the running image by itself. The `platform.example.com/owner` annotation stores ownership info, but does not automatically grant RBAC permissions to that team.

An annotation only has special effect when a controller or tool is configured to read it. Do not assume an annotation automatically triggers Spring refresh, service discovery, or metrics collection.

Kubernetes describes both metadata types in [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) and [Annotations](https://kubernetes.io/docs/concepts/overview/working-with-objects/annotations/).

### 1.1. Naming conventions help tools cooperate

Commonly used labels:

| Label | Meaning to keep consistent |
| --- | --- |
| `app.kubernetes.io/name` | Application name |
| `app.kubernetes.io/instance` | A specific installation of the application |
| `app.kubernetes.io/version` | Declared application version |
| `app.kubernetes.io/component` | Component in the architecture |
| `app.kubernetes.io/part-of` | Larger system the application belongs to |
| `app.kubernetes.io/managed-by` | Tool managing the resources |

These are conventions recommended by Kubernetes, not an automatic application registration mechanism. Apply them consistently across the Deployment, Pod template, Service, and ConfigMap when they belong to the same application. See [Recommended Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/).

### 1.2. Limits to remember when writing YAML

Keys can include a DNS prefix and a name segment, such as `platform.example.com/owner`. For labels, values are at most 63 characters long and may be empty; if non-empty, they must begin and end with an alphanumeric character from the supported character set. Do not use a sentence with spaces as a label value.

Annotation values must still be **strings** in YAML:

```yaml
annotations:
  platform.example.com/build-number: "42"
  platform.example.com/feature-enabled: "true"
```

Quotation marks prevent YAML from interpreting values as numbers or booleans. Use an organization-managed prefix for custom metadata; do not invent keys inside prefixes reserved for Kubernetes.

## 2. Deployment metadata does not automatically become Pod metadata

A Deployment has at least two metadata locations to distinguish:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  labels:
    app.kubernetes.io/name: catalog
  annotations:
    platform.example.com/owner: team-release
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog
      app.kubernetes.io/instance: catalog-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog
        app.kubernetes.io/instance: catalog-demo
        app.kubernetes.io/version: "1.0.0"
      annotations:
        platform.example.com/owner: team-platform
    spec:
      containers:
        - name: app
          image: registry.example.com/training/catalog:1.0.0
```

In the structural snippet above:

- `metadata.annotations` describes the Deployment object.
- `spec.template.metadata.annotations` is the metadata template for new Pods.
- The Downward API inside the container reads metadata of the **Pod containing the container**, so the Pod's `owner` annotation is `team-platform`.
- The Pod's `metadata.name` is the generated Pod name, not the Deployment's `catalog` string.

Do not infer the Deployment name by slicing the Pod name string. Name-generation components can change; if you need the application or instance name, declare a label with that meaning.

### 2.1. Choosing stable selectors

The Deployment's selector must match labels in the Pod template and cannot be arbitrarily modified after an `apps/v1` Deployment is created. Version changes with every release, so it usually stays outside the selector.

A Service can select Pods using two stable labels:

```yaml
spec:
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/instance: catalog-demo
```

A Service selector matches Pod labels, not annotations or the Deployment name. If you want a Service to serve multiple versions during a rollout, do not put a continuously changing version inside the selector without designing a traffic-shifting strategy.

Modifying the Pod template can trigger a rollout. Editing metadata only at the Deployment level does not change the Pod template. See [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

## 3. Downward API brings the Pod's own info into the container

Basic data flow:

```mermaid
flowchart LR
    T[Pod template in Deployment] --> P[Pod metadata and spec]
    P --> K[Kubelet]
    K --> E[Environment when creating container]
    K --> V[Files in downwardAPI volume]
    E --> S[Spring application]
    V --> S
```

There are two ways to use it:

1. `env.valueFrom.fieldRef` or `env.valueFrom.resourceFieldRef` to create environment variables.
2. `volumes[].downwardAPI.items` to create files, then mount the volume into a container.

This is a kubelet mechanism supplying data to workloads. Reading Downward API environment variables or files by itself does not require the application to have a Kubernetes client, API token, or Pod get/list permissions.

The Downward API only supports a defined set of fields. `fieldPath` is not an arbitrary JSONPath to traverse the entire object graph. You cannot directly pull a Deployment annotation, a Node's zone label, or a list of other Pods by writing an arbitrary path.

### 3.1. Choosing the channel by data field

| Pod field | Via environment | Via Downward API file |
| --- | --- | --- |
| `metadata.name` | Yes | Yes |
| `metadata.namespace` | Yes | Yes |
| `metadata.uid` | Yes | Yes |
| `metadata.labels['key']` | Yes | Yes |
| `metadata.annotations['key']` | Yes | Yes |
| `spec.nodeName` | Yes | Not via volume fieldRef |
| `spec.serviceAccountName` | Yes | Not via volume fieldRef |
| `status.podIP`, `status.hostIP` | Yes | Not via volume fieldRef |
| `metadata.labels`, entire map | No | Yes |
| `metadata.annotations`, entire map | No | Yes |

The list may expand across versions; check your cluster against [Kubernetes — Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/).

To retrieve a prefixed label, use key-lookup syntax:

```yaml
- name: APP_VERSION
  valueFrom:
    fieldRef:
      fieldPath: metadata.labels['app.kubernetes.io/version']
```

Dots and slashes here are part of the **key name**, not nested property levels to traverse.

## 4. Resource data uses resourceFieldRef

`fieldRef` selects a Pod field. `resourceFieldRef` selects a request or limit of a container.

Example:

```yaml
env:
  - name: CPU_LIMIT_MILLICORES
    valueFrom:
      resourceFieldRef:
        containerName: app
        resource: limits.cpu
        divisor: 1m
  - name: MEMORY_LIMIT_MIB
    valueFrom:
      resourceFieldRef:
        containerName: app
        resource: limits.memory
        divisor: 1Mi
```

With container `app` having:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "384Mi"
  limits:
    cpu: "500m"
    memory: "768Mi"
```

Expected values:

| Reference | Divisor | Resulting string |
| --- | --- | --- |
| `limits.cpu` | `1m` | `500` |
| `requests.cpu` | `1m` | `250` |
| `limits.memory` | `1Mi` | `768` |
| `requests.memory` | `1Mi` | `384` |

The divisor determines the unit of representation; the returned value is a numeric string without an appended unit suffix. Include the unit in variable names to avoid mistaking `500` for 500 CPUs or `768` for 768 bytes.

If no divisor is specified, the default is `1`, corresponding to CPU cores or bytes of memory. The result is an integer, so use `1m` when expressing fractional CPUs in millicores. For the example above, do not use a core-rounded result to assume the container was granted a whole core.

Additional notes:

- `containerName` is the name in `spec.containers[].name`, not the image name or Deployment name.
- The example declares explicit limits so the comparison is meaningful. If CPU/memory limits are omitted, fallback behavior may reflect node allocatable capacity; do not treat that as budget dedicated solely to the application.
- These fields describe **resource configuration**, not live CPU usage, RSS, heap, or latency.
- Exposing limits to the environment does not automatically tune `-Xmx` or cap thread pools.

Exporting resources to files and the role of divisors are covered in [Expose Pod Information to Containers Through Files](https://kubernetes.io/docs/tasks/inject-data-application/downward-api-volume-expose-pod-information/).

## 5. Practice Deployment with both environment and volume

The example uses the `pod-context` application in the `spring-cloud-lab` namespace. The goal is to read the same `owner` annotation via both channels and observe behavior when the annotation changes.

Prepare a Spring Boot application image with:

- A web server on port `8080` and the `/runtime` controller shown in the next section.
- Actuator with liveness/readiness health groups, default base path `/actuator`, sharing the application port.
- JVM settings suited to the `768Mi` limit and security allowing calls to the paths in the exercise.
- Features requiring direct Kubernetes API calls left disabled.
- If you want to run the `printenv` and `cat` commands in the examples, the image needs those executables; they are not always present in minimal images.

Save the practice manifest as `pod-context.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pod-context
  namespace: spring-cloud-lab
  labels:
    app.kubernetes.io/name: pod-context
    app.kubernetes.io/instance: pod-context-demo
  annotations:
    platform.example.com/owner: team-release
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: pod-context
      app.kubernetes.io/instance: pod-context-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: pod-context
        app.kubernetes.io/instance: pod-context-demo
        app.kubernetes.io/version: "1.0.0"
        app.kubernetes.io/component: backend
        platform.example.com/environment: lab
      annotations:
        platform.example.com/owner: team-platform
        platform.example.com/build-id: build-0042
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.com/training/pod-context:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SERVER_PORT
              value: "8080"
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
            - name: MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE
              value: health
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
            - name: POD_IP
              valueFrom:
                fieldRef:
                  fieldPath: status.podIP
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName
            - name: APP_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['app.kubernetes.io/version']
            - name: POD_OWNER
              valueFrom:
                fieldRef:
                  fieldPath: metadata.annotations['platform.example.com/owner']
            - name: CPU_LIMIT_MILLICORES
              valueFrom:
                resourceFieldRef:
                  containerName: app
                  resource: limits.cpu
                  divisor: 1m
            - name: MEMORY_LIMIT_MIB
              valueFrom:
                resourceFieldRef:
                  containerName: app
                  resource: limits.memory
                  divisor: 1Mi
          resources:
            requests:
              cpu: "250m"
              memory: "384Mi"
            limits:
              cpu: "500m"
              memory: "768Mi"
          volumeMounts:
            - name: podinfo
              mountPath: /etc/podinfo
              readOnly: true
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
      volumes:
        - name: podinfo
          downwardAPI:
            items:
              - path: name
                fieldRef:
                  fieldPath: metadata.name
              - path: uid
                fieldRef:
                  fieldPath: metadata.uid
              - path: labels
                fieldRef:
                  fieldPath: metadata.labels
              - path: annotations
                fieldRef:
                  fieldPath: metadata.annotations
              - path: owner
                fieldRef:
                  fieldPath: metadata.annotations['platform.example.com/owner']
              - path: cpu-limit-millicores
                resourceFieldRef:
                  containerName: app
                  resource: limits.cpu
                  divisor: 1m
              - path: memory-limit-mib
                resourceFieldRef:
                  containerName: app
                  resource: limits.memory
                  divisor: 1Mi
```

Replace the illustrative image address with a real image. The resource and probe numbers are test inputs and must be tuned to the application.

`volumes` sits in the Pod spec, at the same level as `containers`. `volumeMounts` sits inside the container. `path: owner` creates the file `/etc/podinfo/owner` once the volume is mounted at `/etc/podinfo`.

The example disables token automount because it uses only the Downward API. This does not prevent kubelet from supplying Pod data via environment and volumes. If you add a client that reads ConfigMaps/Secrets or uses discovery via the API, you must redesign identity, credentials, and RBAC for that feature; do not blindly copy the token-disabling setting to every application. ServiceAccount mechanics are presented in [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

## 6. Reading data in the Spring application

Spring Boot can read the environment via `Environment` or bind it to structured configuration. A manifest-chosen name like `POD_NAME` does not automatically become a special Spring Cloud Kubernetes feature.

The following controller illustrates reading the environment and reopening the `owner` file on each request:

```java
package com.example.podcontext;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PodRuntimeController {

    private final Environment environment;
    private final Path ownerFile = Path.of("/etc/podinfo/owner");

    public PodRuntimeController(Environment environment) {
        this.environment = environment;
    }

    @GetMapping("/runtime")
    public Map<String, String> runtime() throws IOException {
        return Map.of(
            "podName", required("POD_NAME"),
            "podUid", required("POD_UID"),
            "namespace", required("POD_NAMESPACE"),
            "version", required("APP_VERSION"),
            "ownerFromEnv", required("POD_OWNER"),
            "ownerFromFile", Files.readString(ownerFile).strip(),
            "cpuLimitMillicores", required("CPU_LIMIT_MILLICORES"),
            "memoryLimitMiB", required("MEMORY_LIMIT_MIB")
        );
    }

    private String required(String key) {
        return environment.getRequiredProperty(key);
    }
}
```

The controller must lie within component scan scope. This is a diagnostic endpoint for a learning environment; expose only fields needed for verification and apply appropriate access controls in real systems.

Key points of the example:

- `Environment` reads configuration values passed into the process; in this lesson no other source overrides these keys.
- `Files.readString` reopens the file path on each request, letting you see contents updated by kubelet.
- Mounting files alone does not automatically create a Spring property source.
- If the application reads the file once and stores it in a bean, changing the file does not automatically change the cached value.

When you need custom application property names, you can map environment variables in `application.yaml`:

```yaml
app:
  runtime:
    pod-name: ${POD_NAME:local}
    namespace: ${POD_NAMESPACE:local}
```

The `local` default serves local runs outside Kubernetes; during deployment verification, confirm real values are injected. Reading methods and property source precedence are described in [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

## 7. Metadata files have their own format and lifecycle

The volume in the example creates these files:

```text
/etc/podinfo/
├── name
├── uid
├── labels
├── annotations
├── owner
├── cpu-limit-millicores
└── memory-limit-mib
```

The `owner` file contains just the value of the annotation, for example:

```text
team-platform
```

The `labels` and `annotations` files contain the whole map in a line-by-line format, for example:

```text
app.kubernetes.io/name="pod-context"
app.kubernetes.io/version="1.0.0"
```

Values in the map are escaped; do not assume the entire file is JSON or YAML. Annotations can also contain equals signs, quotes, or newlines. If you only need one field, projecting that field into its own file is easier to read and verify than parsing the whole map yourself.

Metadata in files does not consist solely of keys you originally wrote: controllers or admission webhooks may add keys. Do not put passwords, tokens, or Secret contents into annotations just for convenient export via the Downward API. When the application only needs a few keys, project only those keys in real configurations.

### 7.1. Mount the whole directory if updates are needed

The example uses:

```yaml
volumeMounts:
  - name: podinfo
    mountPath: /etc/podinfo
    readOnly: true
```

Do not add `subPath: owner` if the goal is to receive annotation updates via the volume. Downward API mounts using subPath do not receive updates the way whole-volume mounts do.

Kubelet replaces data via links inside the volume. The application needs to reopen the path when reading; holding an old file descriptor or watching modifications only on the old inode may not yield the expected results. See [Expose Pod Information to Containers Through Files](https://kubernetes.io/docs/tasks/inject-data-application/downward-api-volume-expose-pod-information/).

## 8. Environment and volumes differ when metadata changes

| Scenario | Current process environment | Downward API file |
| --- | --- | --- |
| Container just created | Receives data from creation time | Created from Pod data |
| Annotation edited on the Pod itself, container not restarted | Does not change automatically | May update after kubelet syncs |
| Non-selector label edited on the Pod itself | Does not change automatically | Label file or labels map may update |
| Metadata edited at Deployment level | Does not change automatically | Does not turn Deployment metadata into Pod metadata |
| Metadata edited in Pod template, new Pod created | New container receives new value | New Pod's volume receives new data |

Do not treat volume updates as instantaneous. Distinguish when the API accepts the change, when kubelet updates the file, and when the application re-reads the file.

If the cluster supports in-place CPU/memory resizing, resource field update behavior also depends on the feature and version in use. Do not expect a process's environment to change when the container is not recreated. Nor does the JVM automatically recalculate max heap just because a file describing limits changed.

## 9. Hands-on comparison on the same Pod

The following commands use PowerShell. The person running `kubectl` needs permissions to manipulate resources in the test environment; those permissions are distinct from the permissions of the application inside the Pod.

### 9.1. Create and observe the workload

Create the namespace if it does not already exist:

```powershell
kubectl config current-context
kubectl create namespace spring-cloud-lab
```

Validate and then apply the manifest:

```powershell
kubectl apply --dry-run=server -f .\pod-context.yaml
kubectl apply -f .\pod-context.yaml
kubectl rollout status deployment/pod-context -n spring-cloud-lab --timeout=300s
kubectl get pods -n spring-cloud-lab -l app.kubernetes.io/instance=pod-context-demo --show-labels
```

Select the Ready Pod after rollout. In subsequent commands, replace the placeholder name with the actual name:

```powershell
$podName = "pod-context-replace-with-actual-pod-name"
$uidBefore = kubectl get pod $podName -n spring-cloud-lab -o jsonpath='{.metadata.uid}'

kubectl get pod $podName -n spring-cloud-lab -o yaml
kubectl exec $podName -n spring-cloud-lab -c app -- printenv POD_NAME POD_NAMESPACE APP_VERSION POD_OWNER CPU_LIMIT_MILLICORES MEMORY_LIMIT_MIB
kubectl exec $podName -n spring-cloud-lab -c app -- cat /etc/podinfo/owner
kubectl exec $podName -n spring-cloud-lab -c app -- cat /etc/podinfo/labels
```

If the image lacks `cat` or `printenv`, use the `/runtime` endpoint instead of those commands.

Initial results to verify:

| Data | Expected value |
| --- | --- |
| Namespace | `spring-cloud-lab` |
| Version | `1.0.0` |
| Pod Owner | `team-platform` |
| Deployment-level Owner | `team-release`, not the source of files inside the Pod |
| CPU limit in millicores | `500` |
| Memory limit in MiB | `768` |
| Pod name and UID | Matches data of the exact Pod under test |

### 9.2. Calling the Pod's own endpoint

```powershell
kubectl port-forward "pod/$podName" -n spring-cloud-lab 18080:8080
```

Keep the tunnel running. In another PowerShell window:

```powershell
curl.exe -fsS http://localhost:18080/runtime
```

Both `ownerFromEnv` and `ownerFromFile` should initially be `team-platform`.

Port-forwarding directly to a specific Pod keeps the experiment from mixing results across replicas or revisions. If the Pod is replaced or the container restarts, re-verify the target object and test conditions.

### 9.3. Editing the annotation on the live Pod

In the window holding `$podName`, run:

```powershell
kubectl annotate pod $podName -n spring-cloud-lab platform.example.com/owner=team-application --overwrite
kubectl get pod $podName -n spring-cloud-lab -o jsonpath='{.metadata.annotations}'
```

Call `/runtime` again after sync cycles. Do not restart the container in this step.

Expected results on the **same process**:

| Field | After the file has updated |
| --- | --- |
| `ownerFromEnv` | `team-platform` |
| `ownerFromFile` | `team-application` |
| `podUid` | Unchanged |
| Restart count | Did not increase due to this annotation edit |

Re-verify UID and restart count:

```powershell
kubectl get pod $podName -n spring-cloud-lab -o jsonpath='{.metadata.uid}'
kubectl get pod $podName -n spring-cloud-lab -o jsonpath='{.status.containerStatuses[?(@.name=="app")].restartCount}'
```

Compare the UID with `$uidBefore`. If the container restarted due to an unrelated error, the new environment may differ; in that case do not use the result to draw conclusions about updates on the old process.

### 9.4. Editing Deployment metadata, then editing the template

Try editing the annotation at the Deployment level:

```powershell
kubectl annotate deployment pod-context -n spring-cloud-lab platform.example.com/owner=team-release-new --overwrite
```

This operation does not automatically update the `owner` annotation on the Pod under test. Nor does it trigger a rollout just because Deployment-level metadata changed.

To change metadata for Pods created going forward, edit `spec.template.metadata.annotations` in `pod-context.yaml`, for example:

```yaml
spec:
  template:
    metadata:
      annotations:
        platform.example.com/owner: team-application-v2
```

This snippet illustrates where to edit in the full manifest, not a standalone Deployment. After editing the full file:

```powershell
kubectl apply -f .\pod-context.yaml
kubectl rollout status deployment/pod-context -n spring-cloud-lab --timeout=300s
kubectl get pods -n spring-cloud-lab -l app.kubernetes.io/instance=pod-context-demo
```

The new Pod has a new UID. In the new container, both environment and file receive `team-application-v2`. Select the new Pod and reopen port-forward to verify.

Editing a Pod directly is only for experimentation or handling specific incidents; that value does not become the template for replacement Pods. During practice, do not edit selector labels on a Pod to test live updates, as doing so can alter how controllers or Services select that Pod.

## 10. Combining with Spring Cloud Kubernetes within proper scope

### 10.1. Passing namespace without hard-coding

An application with a Kubernetes client can receive its namespace via a direct configuration variable:

```yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
```

This variable supplies data for `spring.cloud.kubernetes.client.namespace`. Knowing the namespace does not grant API access permissions. If the client needs to read ConfigMaps, Secrets, or discovery data, you still need appropriate authentication and RBAC configuration.

A configuration source's own namespace can be declared differently from the client's default namespace. Do not assume that having one namespace variable makes every component access the exact same scope. See [Spring Cloud Kubernetes — Namespace resolution](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/namespace-resolution.html).

### 10.2. Service labels and Pod labels do not substitute for one another

If using `spring.cloud.kubernetes.discovery.service-labels` to filter services, the filter inspects **Service** labels. Attaching similar labels only to Pods is not enough for a Service to match the filter.

Example excerpt of a Service definition:

```yaml
metadata:
  name: catalog
  labels:
    platform.example.com/discovery-scope: internal
spec:
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/instance: catalog-demo
```

A Service's `metadata.labels` serves to identify the Service. A Service's `spec.selector` selects Pods. The two maps can use different keys because they answer two different questions. See [Spring Cloud Kubernetes — DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Spring Cloud LoadBalancer also does not automatically interpret a custom annotation placed on a Pod as an instance-selection rule. Metadata only affects behavior if the consuming component is configured for and supports that meaning.

### 10.3. Pod metadata file changes do not mean Spring configuration refresh

Configuration Watcher addresses watching Kubernetes configuration sources and triggering application updates via supported mechanisms. It does not turn every Downward API file into a refreshable Spring configuration source.

If business logic needs updated values from a Pod metadata file, you must design how it re-reads, validates data, and updates application state. The `/runtime` endpoint in this lesson does so by reopening the file per request; a bean that cached the data needs a different mechanism. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

## 11. Using metadata for operational observability

Fields useful in startup logs or structured logs:

- Application name and version verified against the released image.
- Namespace, Pod name, and Pod UID to correlate with the exact Pod lifecycle.
- Build ID or release ID needed for investigation.
- Routing information required by system policy.

Keep meanings distinct:

- Pod UID distinguishes Pods even when names are reused; it is not a stable business identity.
- Pod IP and node name reflect runtime placement, not stable addresses for clients to hard-code when calling services.
- An annotation exported to the environment is not proof of authentication or authorization.
- Metadata attached by the deployment team must stay consistent with the image; a version label does not by itself prove the image contents.

Do not put every annotation and UID into every metrics label. Per-Pod or high-cardinality fields can cause time series counts to explode. Choose field sets tailored to logging, metrics, and tracing rather than copying all metadata into every system.

## 12. Common errors and how to check them

| Symptom | Cause to check | How to verify |
| --- | --- | --- |
| Annotation in Pod has unexpected value | Set on Deployment metadata instead of Pod template | Compare both objects and `spec.template.metadata` |
| `fieldPath` rejected | Selected a field unsupported by Downward API or wrong key syntax | Check field, env/volume channel, and cluster version |
| Cannot get all labels into one env var | Map-style `metadata.labels` is only supported via files | Export a specific label or use a volume |
| Env value unchanged after annotate | Environment comes from container creation time | Compare UID, restart count, and file |
| File unchanged after Pod update | Not yet synced, `subPath` mount, or app holding stale data | Re-read path inside container and check volumeMount |
| File changed but bean keeps old value | App reads once or caches | Check bean lifecycle and reload logic |
| Received CPU in unexpected units | Unsuitable divisor | Compare `1m` against declared CPU limit |
| Resource output larger than expected | No limit declared, reading wrong container, or wrong unit | Inspect live Pod spec and `containerName` |
| Discovery filters wrong services | Label placed on Pod while filter inspects Service | Check `Service.metadata.labels` |
| Enabled API client then hit auth error | Kept token-disabled setting from Downward API example | Review ServiceAccount, credentials, and actual client needs |
| Verification results change unexpectedly | Reading a different Pod, different revision, or container restarted | Check Pod name, UID, and restart count |

Some status inspection commands:

```powershell
kubectl describe pod $podName -n spring-cloud-lab
kubectl logs $podName -n spring-cloud-lab -c app
kubectl get deployment pod-context -n spring-cloud-lab -o yaml
kubectl get pod $podName -n spring-cloud-lab -o yaml
```

Upon completing this lesson, you should be able to trace the source of each value: metadata on which object, which field is projected into the container, via environment or file, when it can change, and how the application re-reads it. This forms the basis for using metadata for its intended purpose without adding Kubernetes API clients or permissions beyond what is required.
