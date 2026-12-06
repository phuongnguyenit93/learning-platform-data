# Managing Initialization Tasks Before the Main Application Runs

An application often needs to finish several tasks before it can serve requests: preparing configuration files, creating directories, adjusting permissions on volumes, downloading seed data, or confirming that a dependent service is ready. Putting all of these steps into the main process makes application startup harder to control and makes it difficult to distinguish preparation failures from business-logic failures.

Kubernetes provides **init containers** to run these preparation tasks within the Pod lifecycle. Regular init containers run before application containers, must complete successfully, and only then allow the next step to begin. This lets operators describe initialization ordering right in the Pod template and have kubelet enforce the same rules across nodes.

In the **DevOps Orchestration Fundamentals** module, init containers are part of workload lifecycle management: the cluster must move a Pod through its preparation phase before the main application operates, while tracking failures, retrying, and replacing Pods when needed. This lesson focuses on how to declare, coordinate, bound, and diagnose those initialization tasks.

## Learning objectives

After this lesson, learners can:

- Explain the role and execution order of init containers in a Pod.
- Choose appropriate use cases for init containers and distinguish them from application containers or long-running sidecars.
- Share data between an init container and the application using Pod volumes.
- Design initialization tasks that are safe to rerun, time-bounded, and emit clear logs.
- Monitor init container status and identify why a Pod has not started its application containers.

## 1. What problems do init containers solve?

A Pod can contain multiple application containers and an `initContainers` list. Regular init containers run before the containers in the `containers` field. Kubernetes executes init containers in the order they are declared: the first init container must exit successfully before the next begins; all init containers must finish successfully before application containers are started.

For example, a web service might need to:

- Copy configuration files from a ConfigMap into a shared volume and normalize read permissions.
- Wait until DNS and the endpoint of a dependent service become reachable.
- Download a required dataset or public certificates into a temporary volume.
- Verify a simple precondition before launching the main process.

An init container can use a different image from the main application. Because each task is packaged separately, the preparation image may contain only the needed tools such as a shell, `wget`, `cp`, or check utilities. The main application does not need to carry all those tools.

Because init containers run inside the same Pod as application containers, they can use the Pod's network and the volumes declared for the Pod. A common way to pass preparation output is to write files to an `emptyDir` or suitable volume, then mount that volume into the application container.

## 2. Execution order and lifecycle

Once a Pod has been assigned to a node by the scheduler, kubelet on that node begins executing the Pod specification. For regular init containers, the basic flow is:

1. Kubelet prepares the required volumes and environment for the Pod.
2. The first init container is created and run.
3. When the init container's process exits with exit code `0`, kubelet marks it complete and moves to the next init container.
4. If an init container fails, kubelet retries starting it according to the Pod's restart policy.
5. Once all init containers complete successfully, kubelet starts the application containers in `containers`.
6. Kubelet continues monitoring application containers and updating Pod status.

```mermaid
flowchart TD
    A[Pod assigned to node] --> B[Kubelet prepares volumes and sandbox]
    B --> C[Run init container 1]
    C --> D{Exit code = 0?}
    D -->|No| E[Retry per restart policy]
    E --> C
    D -->|Yes| F{More init containers?}
    F -->|Yes| G[Run next init container]
    G --> D
    F -->|No| H[Start application containers]
    H --> I[Monitor readiness and application lifecycle]
```

This ordering applies to regular init containers. They do not run in parallel with one another and do not run concurrently with application containers. If an init container waits indefinitely because a dependency is unavailable, the main application will not start.

### What happens when an init container fails?

Retry behavior depends on the Pod's `restartPolicy`:

- With `Always` or `OnFailure`, kubelet keeps retrying the init container until it finishes successfully.
- With `Never`, if an init container fails, the Pod is marked `Failed` instead of retrying the init container within that Pod.

Pods managed by a Deployment typically use `restartPolicy: Always`. For Jobs, Pods typically use `OnFailure` or `Never` depending on the design. If a Pod is replaced by a new Pod, the new Pod's init containers run again from the beginning. Therefore, initialization tasks must tolerate repeated execution; do not assume an init command runs only once cluster-wide.

When an application container restarts inside the same Pod, that does not mean the entire Pod is recreated. Distinguish between an application process restarting and a Pod being deleted and created anew. Completion state of init containers belongs to the Pod lifecycle and is tracked by kubelet.

## 3. Declaring init containers in a Pod template

Init containers are declared in `spec.initContainers`, at the same level as `spec.containers` in a Pod. Each entry has familiar properties such as `name`, `image`, `command`, `args`, `env`, `resources`, `securityContext`, and `volumeMounts`.

Minimal example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  restartPolicy: OnFailure
  initContainers:
    - name: prepare-workdir
      image: busybox:1.36
      command: ["sh", "-c"]
      args: ["mkdir -p /work/reports && chmod 0750 /work/reports"]
      volumeMounts:
        - name: workdir
          mountPath: /work
  containers:
    - name: worker
      image: registry.example.com/analytics/report-worker:1.0.0
      volumeMounts:
        - name: workdir
          mountPath: /work
  volumes:
    - name: workdir
      emptyDir: {}
```

The init container creates directories in `emptyDir`; the `worker` container sees the same content at `/work` after the init container finishes. `emptyDir` persists for the lifetime of the Pod and is deleted when the Pod is removed from the node. If data must survive Pod replacements, use a PersistentVolume or another appropriate storage system.

Containers in the same Pod share the Pod network. However, each container's individual filesystem is not automatically shared; to pass files between them, mount the same volume. Also verify that the UID/GID and file permissions created by the init container match the user used by the main application.

## 4. Common initialization task patterns

### Preparing configuration or temporary data

An init container can copy files from a ConfigMap into an `emptyDir`, merge template configuration files with non-sensitive settings, or create directory layouts required by the application. This pattern helps when the application requires a specific file layout while the team still wants to manage configuration sources as Kubernetes resources.

If the ConfigMap is updated after the init container has finished, files already copied into `emptyDir` do not update automatically. To apply new content, Pods must be recreated or a custom reload mechanism must be designed. Account for this in the configuration rollout workflow.

### Waiting for dependent services to be ready

An init container can probe the endpoint of a database, internal API, or other service before letting the main application run. Use DNS/service names rather than fixed Pod IPs, because Pods can be replaced and IP addresses can change.

Waiting must have a timeout or bounded retry count. If an init container waits indefinitely, the Pod can stay stuck in initialization and never start the main application. Furthermore, a successful connectivity check only proves the endpoint responded to the probe; it does not guarantee that schemas, permissions, or business data are ready.

### Checking and preparing simple conditions

An init container can verify that a required file exists, validate configuration syntax, or set volume permissions. These actions should be brief, produce clear outcomes, and exit with a nonzero code when unable to finish.

For critical data-mutating operations such as database migrations, be cautious when running them in init containers of a multi-replica Deployment. Each new Pod could run the same migration concurrently. If the migration tool lacks locking coordination and idempotency, Pods can conflict or perform duplicate changes. Shared migrations are usually better suited to a Job or a dedicated once-per-release step with ordering and recovery controls.

## 5. Example: preparing configuration then waiting for a database

Suppose the `catalog` service must read `/etc/catalog/app.yaml` and start only after the database responds on its health endpoint. A ConfigMap provides the source config file; the first init container copies it to `emptyDir`; the second init container checks the database with a bounded retry count; finally, the main application container uses the prepared file.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
data:
  app.yaml: |
    http:
      port: 8080
    logging:
      level: info
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      volumes:
        - name: source-config
          configMap:
            name: catalog-config
        - name: runtime-config
          emptyDir: {}
      initContainers:
        - name: prepare-config
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - cp /source/app.yaml /work/app.yaml && chmod 0444 /work/app.yaml
          volumeMounts:
            - name: source-config
              mountPath: /source
              readOnly: true
            - name: runtime-config
              mountPath: /work
        - name: wait-for-database
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              for i in $(seq 1 60); do
                if wget -q -T 2 -O /dev/null http://database:8080/readyz; then
                  echo "database is ready"
                  exit 0
                fi
                sleep 2
              done
              echo "database did not become ready in time" >&2
              exit 1
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.1.0
          args: ["--config=/etc/catalog/app.yaml"]
          volumeMounts:
            - name: runtime-config
              mountPath: /etc/catalog
              readOnly: true
```

In this example:

1. `prepare-config` mounts the ConfigMap at `/source`, copies `app.yaml` to the `runtime-config` volume, and sets read permissions.
2. Only after the first step succeeds does `wait-for-database` start. It queries the `database` Service endpoint up to 60 times, with a short timeout per attempt and a pause between retries.
3. When the database responds successfully, the init container exits with code `0`; only then does kubelet start the `catalog` container.
4. The `catalog` container mounts the same volume at `/etc/catalog` and reads the prepared file.

The `database` Service in the example must exist in the corresponding namespace and expose `/readyz` on port `8080`. If the database only has a TCP port without an HTTP health endpoint, replace the check with a tool suitable for that protocol. Do not assume a minimal image includes every network utility.

Never wait on a dependency that itself waits for the application in the same Pod to start. For example, if an init container waits on a Service whose only endpoint comes from the application container of that very Pod, a circular dependency occurs: init never finishes so the application never starts, the Service has no ready endpoint, and init keeps waiting. Design dependencies to start independently.

## 6. Differences among init containers, application containers, and sidecars

| Container type | Timing and lifecycle | Typical purpose |
|---|---|---|
| Regular init container | Runs sequentially before application containers and must exit successfully | Preparing files, checking preconditions, waiting on dependencies |
| Application container | Runs after all regular init containers finish | Running the main workload process |
| Sidecar | Runs alongside the application for the duration the Pod is active | Proxy, log agent, syncing, or continuous support |

Regular init containers are not suitable for running daemons that must stay alive with the application. If you need a proxy, agent, or long-running supporting process, use a sidecar. Kubernetes also supports **restartable init containers** (native sidecars): containers declared in `initContainers` with `restartPolicy: Always` that continue running alongside application containers. These have different semantics from regular init containers; verify the Kubernetes version and cluster configuration support before using them.

Regular init containers do not support `startupProbe`, `readinessProbe`, `livenessProbe`, or lifecycle hooks like application containers do. Completion is determined by process state and exit code. Therefore, an init container must manage timeouts, retries, and clear error reporting inside its own script.

## 7. Resources and security for initialization tasks

Init containers may need significantly different resources from the main application. For example, a data extraction step might briefly require high CPU or memory, whereas the application uses less during steady-state operation.

For regular init containers, the scheduler must account for their resource requests. Under the basic calculation per resource type, the Pod's effective request is the greater of the sum of application container requests and the highest single init container request; Pod overhead, if any, is added according to the corresponding rules. Thus, an init container with a very high memory request can prevent a Pod from scheduling even if the application container uses little memory.

Security principles to apply:

- Choose small init images from trusted sources with traceable versions.
- Run as a non-root user when elevated privileges are unnecessary; avoid `privileged` and excess capabilities.
- Mount only the ConfigMaps, Secrets, and volumes strictly needed; mount read-only whenever possible.
- Never print tokens, passwords, or Secret contents to stdout/stderr because logs may be readable by many users.
- When writing to a shared volume is needed, restrict the init container's paths and write permissions.
- Grant least-privilege API access. If the init container does not need to call the Kubernetes API, consider disabling automatic ServiceAccount token mounting for the Pod.

Containers in the same Pod share the Pod-level ServiceAccount identity and the volumes declared for the Pod. Do not treat an init container as an independent security boundary separate from application containers.

## 8. Designing initialization tasks to rerun safely

Kubernetes may rerun an init container when it fails and may create new Pods during self-healing or rollouts. Initialization tasks should follow these principles:

**Idempotent (safe to execute repeatedly):** running the same operation again does not corrupt already-prepared state. For example, create directories with `mkdir -p`, copy files in a safely overwritable way, and check state before mutating.

**Bounded by timeouts and retry limits:** waiting for a service or downloading data needs a clear deadline. Upon timeout, the init container should exit with an error code and explanatory message rather than hanging forever.

**Diagnosable logs:** log the current step, target endpoint or resource name, and failure reason. Do not log sensitive data.

**No uncoordinated shared side effects:** database migrations, shared account creation, or global state updates can be run concurrently by multiple Pods. Use a Job, distributed lock, or dedicated release step when only one execution at a time must occur.

**Separate preparation from application readiness:** init containers confirm preconditions for the application to start; the application container's readiness probe confirms the application can currently receive traffic. The two signals address different stages.

For a Pod with `activeDeadlineSeconds`, that deadline applies to the Pod's entire active duration, including the init phase. For a Job, `backoffLimit` and `activeDeadlineSeconds` can limit retry attempts or total execution time. These limits prevent failing initialization tasks from running indefinitely.

## 9. Monitoring and diagnosing init containers

When a Pod has not started its main application, check init status first. Useful commands:

```bash
kubectl get pods
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o jsonpath='{.status.initContainerStatuses}'
kubectl get events --sort-by=.lastTimestamp
```

Read logs of an init container by name:

```bash
kubectl logs <pod-name> -c prepare-config
kubectl logs <pod-name> -c wait-for-database
```

If the init container has restarted, inspect logs from the previous run:

```bash
kubectl logs <pod-name> -c wait-for-database --previous
```

Common indicators:

| Indicator | Possible meaning | Where to check |
|---|---|---|
| `Init:0/2` | Neither of the two init steps has finished | Pod Events, first init status, image pull, and volumes |
| `Init:1/2` | First init finished; second init still incomplete | Second init logs, DNS, endpoint, and timeout |
| `Init:Error` or `Init:CrashLoopBackOff` | Init container exited with an error and is retrying, or the Pod failed per restart policy | Exit code, `--previous` logs, command, files, and permissions |
| `ErrImagePull` / `ImagePullBackOff` | Node could not pull the init image | Image reference, registry, pull secret, and connectivity |
| `CreateContainerConfigError` | Missing or invalid config reference | ConfigMap, Secret, keys, and namespace |
| `FailedMount` | Volume could not be mounted | PVC/PV, storage driver, volume name, and permissions |
| Init waits on dependency too long | Endpoint unready or probe uses wrong protocol | DNS, Service, EndpointSlice, port, path, and network policies |
| Init finished but app is NotReady | Preparation finished; issue is in app or readiness condition | Main container logs, readiness probe, and runtime dependencies |

`kubectl describe pod` is particularly helpful because the Events section typically shows whether kubelet failed during image pull, volume mount, sandbox creation, or container execution. When reading status, identify which init container is blocking progress before investigating application containers that have not started yet.

## 10. Common design mistakes

**Waiting on dependencies indefinitely.** A dependent service might never become ready. Having no timeout leaves the Pod stuck in init; use timeouts and clear logs.

**Using an init container to run a long-lived process.** Regular init containers must exit before the application runs. Processes that must coexist with the application should be deployed as sidecars.

**Running shared migrations in every replica.** Multiple Pods can initialize concurrently and modify the database simultaneously. Extract migrations into a Job or coordinated release step and ensure retry safety.

**Writing durable data into emptyDir.** `emptyDir` is deleted when the Pod is removed. Data that must survive Pod replacements must be stored on a PersistentVolume or suitable storage service.

**Forgetting volume permissions.** An init container may create files owned by a different UID/GID than the main application. Align `runAsUser`, `runAsGroup`, `fsGroup`, and file permissions with actual needs.

**Using an incompatible preparation image.** An image might lack a shell or utility called in `command`/`args`; CPU architecture or TLS certificates might also mismatch. Test images independently and pin versions.

## Conclusion

Init containers let you declare tasks that must finish before the main application operates. They run sequentially, can share data via volumes, are retried by kubelet according to the restart policy, and affect when the Pod becomes ready. When initialization tasks are safe to rerun, time-bounded, least-privilege, and clearly logged, workload lifecycles become more predictable and easier to diagnose.
