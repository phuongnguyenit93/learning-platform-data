# Update Limitations of Environment Variables and Volumes

## Lesson objectives

In the **Configuration Updates** chapter of the **SPRING_CLOUD_KUBERNETES** module, one of the most misleading issues is when a ConfigMap has changed yet the application still uses the old value. The cause usually lies in how data is delivered into the container and when the application reads it.

After this lesson, you will be able to:

- Explain why environment variables of a running process do not change when a ConfigMap or Secret changes.
- Distinguish regular directory mounts, `subPath` mounts, and copies created by the application.
- Recognize volume update latency, file descriptor effects, and limitations when reading multiple sources.
- Distinguish a changed file from a changed Spring `Environment`, bean, and application resource.
- Choose rollout or refresh according to the application's actual capabilities, and inspect the right layer.

This lesson focuses on the mechanisms for receiving and consuming configuration data. `DiscoveryClient` and Spring Cloud LoadBalancer do not replace these mechanisms; Configuration Watcher also does not turn every kind of configuration into something directly updatable in place.

## 1. Three layers to inspect separately

Consider a timeout property currently set to `2s` that needs to change to `3s`:

```text
ConfigMap/Secret in Kubernetes API
                |
                v
Environment variable or file visible in container
                |
                v
Value and resources used by the application
```

Three separate events can occur at three different times:

| Layer | Question to answer | Appropriate evidence |
|---|---|---|
| Kubernetes resource | Has the new data version been stored? | Non-sensitive value or version identifier in the exact namespace |
| Container | Does the process receive data via env or file? Has the visible data changed? | Inspect the exact variable or exact path inside the exact container |
| Application | Have the bean, client, or business task adopted the new version? | Trace of the effective configuration and behavioral test |

A successful `kubectl apply` only confirms that the resource operation was accepted. That result does not prove a running process changed its environment, reopened a file, or recreated an HTTP client.

For instance, both of the following states can be mechanically valid:

- API has `3s`, volume already has `3s`, yet the Spring bean still holds `2s`.
- A Pod created before the change uses env `2s`, while a Pod created after the change uses env `3s`, even though both belong to the same Deployment.

## 2. Limitation table by configuration consumption method

| How data is received | When editing data of the same ConfigMap/Secret | What the application needs to do |
|---|---|---|
| `env.valueFrom.configMapKeyRef` | Does not modify the environment of a running process | Start new instances through the rollout workflow |
| `env.valueFrom.secretKeyRef` | Same as env from ConfigMap | Start new instances; verify the credential is still valid |
| `envFrom` | Not a dynamic link to individual keys in the source | Recreate instances to pick up the new environment set |
| Mounting ConfigMap/Secret as a directory | Files projected into the volume can change after a delay | Re-read the exact path and apply the new data |
| Mounting via `subPath` | Does not receive automatic updates from that source | Recreate Pods or change the mount strategy |
| Copying from volume to `emptyDir` at startup | The copy does not automatically follow the source | Provide a mechanism to re-copy and re-apply, or create new Pods |
| Reading a file once into memory | The file may be new while memory remains old | Reload the data or restart |
| Spring Cloud Kubernetes reading via API | Does not go through kubelet's file update path | Needs a re-read/refresh mechanism matching the library |

The update characteristics of `env`, volumes, and `subPath` are documented by Kubernetes in [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) and [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

In this lesson, “volume” refers to volumes receiving ConfigMap/Secret data via standard Kubernetes mechanisms. Do not generalize all conclusions to every volume type, CSI driver, or projected service account token, as those have their own lifecycles.

## 3. Environment variables are inputs at process creation

### 3.1. A key reference is not a watch mechanism

Example snippet of a Pod spec:

```yaml
env:
  - name: APP_CHECKOUT_TIMEOUT
    valueFrom:
      configMapKeyRef:
        name: checkout-config
        key: checkout-timeout
  - name: PAYMENT_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: payment-credentials
        key: token
```

Kubernetes uses this source to prepare the environment when creating the container. When the ConfigMap changes, Kubernetes does not reach into a running JVM to change the value of `System.getenv("APP_CHECKOUT_TIMEOUT")`.

`envFrom` also does not add live update capability. It only changes how multiple keys are selected when preparing the environment.

For an already-running process, calling `System.getenv` again is not a fresh query to the Kubernetes API.

### 3.2. Editing a shell's environment does not edit another JVM

Running `export APP_CHECKOUT_TIMEOUT=3s` inside a shell opened via `kubectl exec` affects only that shell and child processes spawned by it afterward. It does not update the environment of the main JVM that was already started earlier.

Similarly, a sidecar cannot make the Java process pick up a new env set merely by modifying the sidecar's own environment.

When a new env is needed, the clear operational path is a rollout to create new Pods. Do not rely on killing processes, waiting for crashes, or unplanned container restarts as a configuration distribution workflow.

### 3.3. Env data can differ across Pods

If a ConfigMap is edited without rolling out the entire Deployment:

1. Pod A, created before the change, keeps the old env.
2. Scaling up replicas or Pod replacement for another reason creates Pod B.
3. Pod B can receive the new data at startup time.
4. The Service distributes requests to both A and B, causing inconsistent application behavior.

The [Updating Configuration via a ConfigMap](https://kubernetes.io/docs/tutorials/configuration/updating-configuration-via-a-configmap/#update-environment-variables-of-a-pod-via-a-configmap) tutorial illustrates this exact situation where old and new env values coexist across different Pods.

Therefore, when investigating bugs, record the Pod name, creation time, restart count, and effective configuration version.

## 4. Directory mounts: files can change, but not instantaneously

### 4.1. Update path through kubelet

Example mounting an entire ConfigMap into a directory:

```yaml
volumeMounts:
  - name: checkout-config
    mountPath: /etc/checkout-config
    readOnly: true

volumes:
  - name: checkout-config
    configMap:
      name: checkout-config
```

When data in ConfigMap `checkout-config` changes, kubelet can update the projected content in the volume on the node running the Pod. The container does not need API call permissions to receive updates along this path.

`readOnly: true` means the container cannot write to the mount. It does not prevent kubelet from pushing new source data into the volume.

### 4.2. No fixed wait time applies to every cluster

Latency depends on the kubelet sync period and how kubelet detects changes: watch, TTL-based cache, or direct API reads. Kubernetes does not specify a fixed threshold like “every Pod receives updates in exactly 10 seconds.”

A qualitative description:

```text
Time until the new file appears
  depends on detection/cache latency
  + kubelet sync period
  + node connection state and actual node activity
```

The mechanism and latency components are detailed in [Mounted ConfigMaps are updated automatically](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically).

Pods on different nodes do not necessarily update at the same time. “Eventual consistency” is not a simultaneous transaction across all replicas.

### 4.3. The source must remain the one referenced by the Pod

A Pod mounting `checkout-config-v1` does not automatically switch to `checkout-config-v2` just because you created the V2 resource. The source name in the Pod spec is still V1.

With an `immutable: true` resource, that resource's data cannot be edited. To apply a new version, create a new resource, update the reference in the workload template, and deploy new Pods.

Do not delete and recreate a resource with the same name to simulate a safe update. Doing so makes lifecycle and traceability difficult to control, especially while old Pods still reference the old resource.

## 5. Special limitations of subPath and copies

### 5.1. subPath mounts only a partial path

Example mounting a single file:

```yaml
volumeMounts:
  - name: checkout-config
    mountPath: /etc/app/checkout.yaml
    subPath: application.yaml
    readOnly: true
```

This is useful when placing one file at a specific path without mounting an entire directory. However, ConfigMaps/Secrets mounted via `subPath` do not receive automatic source updates. Waiting longer or calling Spring refresh will not make that mount path switch to new data.

If you need to read a file that changes during the Pod's lifecycle, prefer mounting a dedicated directory, such as `/etc/checkout-config`, and configure the application to read the file inside that directory.

If you choose `subPath` due to application requirements, treat configuration changes as changes requiring Pod recreation.

### 5.2. Avoid misunderstanding when a mount shadows an existing directory

Mounting a volume at `/etc/app` makes the volume's contents visible there, shadowing any existing contents from the image at that same path. It does not merge all files from the image with the ConfigMap.

A simpler design is dedicating a separate directory for external configuration and passing that location to the application. If merging or building files from multiple sources is needed, you must manage the lifecycle of the resulting file.

### 5.3. Copying at startup introduces another data layer

Example common flow:

```text
ConfigMap volume
      |
      | init container copies once
      v
emptyDir holding resulting file
      |
      v
Application reads resulting file
```

After the init container finishes, updates to the ConfigMap source do not automatically copy over to `emptyDir`. A sidecar could perform synchronization, but then you must also handle atomic/safe file writes, data validation, and signaling the application to re-read.

The same principle applies to an entrypoint generating a file with `envsubst` or a script reading environment variables: the generated file does not become a live-updating source merely because its initial inputs came from Kubernetes.

## 6. Reading files: reopening the path and keeping configuration consistent

### 6.1. Do not assume files are overwritten in place

On Linux, Kubernetes' projection mechanism uses directory generations and symbolic links to switch to new data. This mechanism is implemented in [Kubernetes AtomicWriter](https://github.com/kubernetes/kubernetes/blob/master/pkg/volume/util/atomic_writer.go).

Consequences when designing a file reader:

- Already-open streams or file descriptors may continue pointing to data from the old generation.
- Watching a single inode may not reliably catch how data is replaced.
- After a change signal, the application should reopen the configuration path and handle transient read errors.
- File watchers should be tested against the actual volume projection mechanism, not only by editing plain files on a developer machine.

Do not write business code that depends on internal directory names like `..data`. That is an implementation detail useful for diagnostics and building watchers, not an application configuration contract.

### 6.2. Multiple reads are not an application transaction

Publishing a file generation does not guarantee that separate file opens by the application see the same generation. If you read a username before the switchover and then read a password afterward, account for the possibility of an inconsistent combination.

Across two distinct resources, such as a ConfigMap and a Secret, there is even less of a shared transaction guaranteeing they reach every Pod simultaneously.

Here is the design consequence you must handle yourself:

1. Read all candidate configuration into a temporary object.
2. Parse and validate all related fields.
3. Verify any required compatibility conditions.
4. Publish the new object only after all steps above succeed.
5. Each request should hold one configuration snapshot for the duration of processing that requires consistency.

For a tightly coupled set of non-sensitive values, using a single configuration document with a version identifier helps reduce data-mixing risks. However, that still does not create a transaction across files, beans, and external systems.

## 7. Experiment: one ConfigMap, three ways of reading

The experiment uses non-sensitive data and a Linux container with a shell to separate Kubernetes behavior from Spring. You need a lab cluster, `kubectl`, and permission to create namespaces—or replace the example namespace with an assigned lab namespace.

Create the deployment manifest `config-limits-lab.yaml` with the following contents:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: config-update-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: limits-demo
  namespace: config-update-lab
data:
  checkout-timeout: "2s"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-observer
  namespace: config-update-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: config-observer
  template:
    metadata:
      labels:
        app: config-observer
    spec:
      automountServiceAccountToken: false
      containers:
        - name: observer
          image: busybox:1.36.1
          command:
            - /bin/sh
            - -c
          args:
            - |
              while true; do
                echo "env=$CHECKOUT_TIMEOUT volume=$(cat /etc/live-config/checkout-timeout) subPath=$(cat /tmp/checkout-timeout-fixed)"
                sleep 5
              done
          env:
            - name: CHECKOUT_TIMEOUT
              valueFrom:
                configMapKeyRef:
                  name: limits-demo
                  key: checkout-timeout
          volumeMounts:
            - name: config
              mountPath: /etc/live-config
              readOnly: true
            - name: config
              mountPath: /tmp/checkout-timeout-fixed
              subPath: checkout-timeout
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: limits-demo
```

The BusyBox image here simply runs an observation tool. When following an organization's image governance policy, replace it with an approved equivalent Linux image pinned by digest. This experiment is not a complete manifest for a production Spring service.

### 7.1. Observing the baseline

```bash
kubectl config current-context
kubectl apply -f config-limits-lab.yaml
kubectl rollout status deployment/config-observer -n config-update-lab --timeout=120s
kubectl logs deployment/config-observer -n config-update-lab --tail=5
kubectl get pods -n config-update-lab -l app=config-observer -o custom-columns='POD:.metadata.name,UID:.metadata.uid,RESTARTS:.status.containerStatuses[0].restartCount'
```

Expected log output:

```text
env=2s volume=2s subPath=2s
```

Record the Pod and UID so you know subsequent observations still belong to the same Pod.

### 7.2. Editing only the ConfigMap data

In the file above, change only `data.checkout-timeout` from `"2s"` to `"3s"`. Do not modify the Pod template.

```bash
kubectl apply -f config-limits-lab.yaml
kubectl get configmap limits-demo -n config-update-lab -o jsonpath='{.data.checkout-timeout}'
kubectl logs deployment/config-observer -n config-update-lab --tail=5
```

Read the logs again after suitable wait intervals to observe the transition. Do not assert that every cluster must update within a fixed number of seconds.

Once the volume has received the new data, expected output:

```text
env=2s volume=3s subPath=2s
```

Explanation:

- `env` keeps the value present when the container was created.
- The `cat` command in the loop reopens the file in the directory mount, so it sees the new data.
- The file mounted via `subPath` retains the old data.
- The Pod template did not change, so reapplying the same Deployment does not trigger a rollout.

Compare the UID and restart count again. If the Pod was replaced or the container restarted during the test, note that before drawing conclusions.

### 7.3. Creating a new Pod to pick up configuration again

```bash
kubectl rollout restart deployment/config-observer -n config-update-lab
kubectl rollout status deployment/config-observer -n config-update-lab --timeout=120s
kubectl get pods -n config-update-lab -l app=config-observer
kubectl logs deployment/config-observer -n config-update-lab --tail=5
```

When the new Pod is created from the current source, expected output:

```text
env=3s volume=3s subPath=3s
```

During a rollout, old and new Pods can coexist. Fetching logs via the Deployment is not a tool for proving every replica received the configuration; target individual Pods when needed.

After the experiment, you can delete the two lab resources:

```bash
kubectl delete deployment config-observer -n config-update-lab
kubectl delete configmap limits-demo -n config-update-lab
```

Only delete the namespace if it is a dedicated namespace with no remaining resources to keep.

## 8. When replacing BusyBox with a Spring application

### 8.1. The application.yaml file must be loaded from the right location

Suppose a ConfigMap provides `application.yaml`:

```yaml
app:
  checkout:
    timeout: 2s
```

If the file is mounted at `/etc/checkout-config/application.yaml`, you can supply the location from the Pod:

```yaml
env:
  - name: SPRING_CONFIG_ADDITIONAL_LOCATION
    value: "file:/etc/checkout-config/"
```

An additional location tells Spring Boot to read the external configuration file at startup. It is not a command that enables continuous file watching.

If individual files hold values and the filenames are property names, that is a configuration tree case, such as `spring.config.import=configtree:/etc/app-secrets/`. Importing a configuration tree also does not promise that every bean or connection will update automatically when files change.

How to declare locations, imports, and configuration trees is described in [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

### 8.2. Values captured during bean initialization can still stay old

Example illustrating a bean that reads `timeout` only when created:

```java
import java.time.Duration;

import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
class CheckoutPolicy {

    private final Duration timeout;

    CheckoutPolicy(Environment environment) {
        this.timeout = environment.getRequiredProperty(
                "app.checkout.timeout", Duration.class);
    }

    Duration timeout() {
        return timeout;
    }
}
```

Suppose the file on the volume changed to `3s`. The `timeout` field does not change on its own because the constructor does not re-run every time the file changes.

Beans using `@Value` or `@ConfigurationProperties` must also be evaluated for source reloading, rebind support, and bean lifecycle. Simply adding a configuration annotation does not create a Kubernetes change-detection mechanism.

Resources built from configuration—such as clients with timeouts, connection pools, or TLS contexts—can retain their own copies of values. Even when a property has been re-read, an existing resource is not necessarily rebuilt.

### 8.3. A new file can be overridden by another source

If you configure both:

```yaml
env:
  - name: APP_CHECKOUT_TIMEOUT
    value: "2s"
```

and the file has `app.checkout.timeout: 3s`, the env variable can take higher precedence than Config Data. Seeing the new file appear does not guarantee the effective value changes.

When diagnosing, inspect environment variables, Java system properties, command-line arguments, profiles, and other external configuration sources. See [Spring Boot PropertySource precedence](https://docs.spring.io/spring-boot/reference/features/external-config.html).

Avoid declaring the same property across multiple sources unless intentional and documented with precedence rules.

## 9. What Configuration Watcher supports and what it does not

Spring Cloud Kubernetes Configuration Watcher can detect changes in watched sources and send refresh notifications to the application as configured. Receiving a notification, re-reading the source, and updating objects are separate steps.

The watcher does not by itself:

- Change the environment of a running JVM.
- Turn a `subPath` mount into a continuously updating mount.
- Modify the Pod spec to switch to a different ConfigMap/Secret name.
- Guarantee that every connection pool or TLS context is refreshable.
- Create a simultaneous transaction across all replicas.

With file-mounted sources, the following sequence can occur:

```text
t0: API stores new version
t1: watcher sees event
t2: app receives refresh
t3: kubelet finally updates file
```

If refresh reads the file at `t2`, it may still read the old version. The parameter `spring.cloud.kubernetes.configuration.watcher.refreshDelay` helps adjust when notifications are sent, but a fixed wait does not replace verifying the applied version. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

For a configuration source read directly via the API, the data path does not depend on volumes in the manner above, yet you must still consider caching, selected sources, and bean lifecycles.

`@RefreshScope` is a bean lifecycle management mechanism in Spring Cloud, not a file watcher. Certain resource types have refresh limitations; do not assume every bean is safe to refresh. See [Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

Enable refresh only when the application clearly needs it and you have verified which objects actually swap safely.

## 10. Choosing an update policy by configuration category

| Change type | Typically suitable policy | What must be proven |
|---|---|---|
| Parameters read only at startup | Rollout creating new Pods | New Pods use the exact data set |
| Bean structure or server parameter changes | Controlled rollout | Starts and serves properly with the new version |
| Business timeout designed to change at runtime | Refresh or a custom dynamic reader | New requests use new value; in-flight requests follow clear rules |
| DB credentials or tokens | Coordinated backend rotation; rollout or supported reload mechanism | Connections/auth sessions actually work with the new version |
| TLS certificates | Library reload mechanism or rollout | TLS context and new connections use the right certificate |
| Multiple properties that must change together | Versioned snapshot or consistent composite rollout | No incomplete configuration is ever published |

If you choose a rollout, editing a same-named ConfigMap does not trigger a Deployment rollout automatically. You can explicitly run `rollout restart` or manage versioned configuration names referenced from the Pod template. Restarting only solves creating a new process; it does not archive old data for rollback.

If you choose in-process updates, a clear processing flow is:

```text
Detect new data
  -> reopen and read all candidates
  -> parse and validate
  -> prepare dependent resources
  -> publish new snapshot
  -> record applied version
```

When data is invalid, you can retain the previously valid version per policy and emit an alert. For security changes such as revoked credentials, never assume the old version remains safe to keep using.

## 11. Observing health and granting access in the right place

### 11.1. Do not use liveness as a configuration distribution mechanism

Intentionally failing liveness to force restarts when configuration changes makes the update workflow depend on failure recovery. That obscures root causes and can trigger mass restarts.

Use a rollout for changes requiring a new process. For live updates, track configuration read and apply status; evaluate readiness strictly based on actual serving capability and service policy.

A Pod remaining Running does not prove the new configuration has taken effect. Conversely, a rejected configuration may not need to kill the Pod if the application can continue serving safely using the previous snapshot.

### 11.2. Do not grant API permissions if you only need mounts

Delivering a ConfigMap/Secret into a container via volume or env does not require the application to have `get` permission on that resource via the Kubernetes API.

If the application actually uses Spring Cloud Kubernetes to read via the API or uses `DiscoveryClient`, grant an identity and RBAC matching those call paths. The Watcher has its own identity and permissions scoped to the watched sources.

A file not updating due to `subPath` is not solved by granting the application extra `list/watch` permissions. An env variable keeping its old value is also not evidence of missing RBAC.

## 12. Troubleshooting workflow when configuration has not taken effect

Work from the outside in:

1. **Identify the exact target:** cluster context, namespace, resource name, Pod name, and container.
2. **Identify the delivery path:** env, directory mount, `subPath`, copied file, or API.
3. **Check lifecycle:** was the Pod recreated, did the container restart, or were new replicas created due to scaling?
4. **Inspect data inside the container:** observe only non-sensitive values or permitted version identifiers.
5. **Check the read path:** which file does the app read, does it reopen or keep a stream open, and are there caches or copies?
6. **Check effective source:** do env, system properties, or command-line arguments override the file?
7. **Check the apply mechanism:** was refresh triggered, and do the beans and related resources support it?
8. **Verify behavior:** test a new request or new connection, then cross-check every necessary replica.

Quick differentiation table:

| Symptom | First cause to check |
|---|---|
| API new, env old | Process has not been replaced yet |
| API new, directory mount still old | Right source? Using `subPath`? Has kubelet synced yet? |
| Primary mount new, output file old | File was copied or generated once |
| File new, Spring returns old value | Source not reloaded or overridden by a higher-precedence source |
| Property new, client behavior old | Client/pool/context still holds initialization configuration |
| Some Pods new, some Pods old | Different lifecycles, different nodes, or update not yet converged |
| Refresh reports success yet behavior unchanged | Wrong source refreshed, ran before new file arrived, or object is not refreshable |

For Secrets, avoid printing the full env, file contents, or manifests to prove an update. Use non-sensitive versions and controlled authentication checks. Never expose hashes of low-entropy passwords as observation labels.

## 13. Hands-on practice to recognize exact boundaries

After completing the lab, you can extend it in three directions:

- Switch from a directory mount to `subPath` and compare the ability to receive updates on the same Pod.
- Write a program that reads a file once at startup and contrast it with one that reopens the file periodically.
- Apply the same configuration to two replicas, modify the data, and record when each replica observes the new version.

Whenever recording results, separate three facts: **version in API**, **version in container**, and **version applied by the app**. Do not use a changed file to conclude beans changed, and do not use Pod Running status to conclude business logic uses the new configuration.

A complete configuration update design must specify how data enters, when it is re-read, who is responsible for applying it, and what evidence confirms the application is using the exact intended version.
