# Using `kubectl logs` with Multiple Containers and Previous Container Instances

## Objectives

In Kubernetes, a Pod can contain an application container, sidecars, and init containers. When a container fails and is restarted by kubelet, the current log and the log of the terminated run provide two different perspectives. After this lesson, you can:

- Identify the correct Pod, namespace, and container name before viewing logs.
- Read logs for a single container or multiple containers, with source names and timestamps.
- Use `--previous` to trace the **immediately preceding container run** after a restart.
- Distinguish a container restart within the same Pod from a Deployment replacing a Pod.
- Narrow down errors such as `CrashLoopBackOff` and understand the limits of `kubectl logs` when operating a cluster.

This content belongs to the **Cluster Observability** chapter, serving the goal of deploying, monitoring, and troubleshooting Kubernetes workloads based on desired state principles and safe operations.

## 1. Where does `kubectl logs` get its data?

Applications in a container typically write logs to **standard output (stdout)** and **standard error (stderr)**. The container runtime writes these streams to logs on the node; kubelet serves them through the Kubernetes API for `kubectl logs` to retrieve.

```mermaid
flowchart LR
    A["Application in container<br/>stdout / stderr"] --> B["Container runtime<br/>logs on node"]
    B --> C["kubelet"]
    C --> D["Kubernetes API server"]
    D --> E["kubectl logs"]
```

Basic command:

```bash
kubectl logs -n <namespace> <pod-name> -c <container-name>
```

Where:

| Component | Meaning |
| --- | --- |
| `-n <namespace>` | Selects the namespace containing the Pod, avoiding inspecting the wrong workload with the same name. |
| `<pod-name>` | The actual Pod name, not the container name or Deployment name. |
| `-c`, `--container` | Selects a specific container in the Pod. |
| `-p`, `--previous` | Views logs of the **container instance terminated immediately before the current one** in the same Pod, if still retained. |

**Data scope:** `kubectl logs` reads stdout/stderr logs managed by the runtime. It does not automatically read arbitrary log files inside the container's filesystem, does not query historical data from a centralized logging system, and does not aggregate logs across all Pods of a Deployment by default.

When durable data is needed across Pod deletions, node replacements, or log rotation, the cluster needs a centralized log collection and storage mechanism.

## 2. Identifying the Pod and container before viewing logs

The first step is to check the context and namespace, especially in multi-cluster environments:

```bash
kubectl config current-context
kubectl get pods -n <namespace>
kubectl get pods -n <namespace> -l app=<app-label> -o wide
```

View the list of application containers and init containers in the Pod:

```bash
kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{.spec.containers[*].name}{"\n"}'

kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{.spec.initContainers[*].name}{"\n"}'
```

Note: The trailing `\` character in the examples is Bash shell line continuation. With PowerShell, you can put the entire command on a single line.

Additionally, `kubectl describe pod` shows the list of containers, statuses, restart counts, and related events:

```bash
kubectl describe pod <pod-name> -n <namespace>
```

A typical Pod may include:

| Container type | Example role | How to get logs |
| --- | --- | --- |
| Application container | Handles HTTP requests | `kubectl logs <pod> -c web` |
| Sidecar | Proxy or log collection | `kubectl logs <pod> -c proxy` |
| Init container | Prepares configuration before app runs | `kubectl logs <pod> -c init-config` |
| Ephemeral container | Diagnostic container added at runtime | Specify its name with `-c` when logs are available for that container. |

When a Pod has multiple containers, **you should always pass `-c`** if you need to inspect a specific source. Depending on configuration and `kubectl` version, omitting `-c` may pick a default container, pick the first container, or require specifying a container name. The `kubectl.kubernetes.io/default-container` annotation can be used to designate a default container; however, a diagnostic command with an explicit `-c` is easier to verify and less error-prone.

## 3. Viewing logs for individual and multiple containers

For example, Pod `checkout-api-7d8f6b8ddc-abc12` has container `api` (application) and `envoy` (proxy):

```bash
# View only application logs
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 -c api

# View only proxy logs
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 -c envoy

# View all containers that kubectl supports fetching logs for in the Pod
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 \
  --all-containers=true --prefix=true --timestamps=true --tail=100
```

Two flags are especially useful when combining logs:

- `--all-containers=true`: fetches logs from multiple containers instead of selecting only one. When you need to correlate accurately with an init container or a specific container, you can still fetch it separately with `-c`.
- `--prefix=true`: prepends Pod/container information to each line to identify the source. `--timestamps=true`: displays the timestamp of each line for easier correlation.

**Do not assume that lines from multiple containers are sorted into a strict global timeline.** Sources may be read and returned independently; rely on timestamps and source identifiers for correlation analysis.

To reduce the volume of logs returned and focus on the incident window:

```bash
# Last 80 lines of container api
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 -c api --tail=80

# Logs generated in the last 15 minutes
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 -c api --since=15m

# Logs starting from a specific RFC3339 timestamp
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 -c api \
  --since-time=2026-11-29T01:00:00Z --timestamps=true

# Limit the amount of data returned
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 -c api --limit-bytes=1048576

# Stream new logs; Ctrl+C to stop
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 \
  -c api -f --since=5m --tail=50 --timestamps=true
```

`--since` uses a relative duration, whereas `--since-time` uses an absolute timestamp; **choose one of the two**. Timestamps are usually in RFC3339 format with a timezone, e.g., the `Z` suffix for UTC. `--tail` limits the number of most recent lines; `--limit-bytes` limits the number of bytes returned. These limits help avoid pulling all logs from a high-traffic workload.

### Multiple Pods belonging to the same workload

A Deployment can own multiple replicas with different Pod names. Use a label selector to view logs from currently matching Pods:

```bash
kubectl get pods -n shop -l app=checkout-api

kubectl logs -n shop -l app=checkout-api \
  --all-containers=true --prefix=true --timestamps=true --tail=50

# Follow multiple Pods/containers; adjust concurrency only when actually needed
kubectl logs -n shop -l app=checkout-api \
  --all-containers=true --prefix=true --follow=true \
  --tail=20 --max-log-requests=10
```

Notes:

- Label selectors only cover **Pods that currently match the label and still exist**, not Pods that have already been deleted.
- `kubectl logs deployment/<deployment-name>` may pick a representative Pod; do not treat it as a complete query of all replicas' logs. Check the Pods and use `-l` when you need multiple Pods.
- `--max-log-requests` adjusts the number of concurrent log request streams when watching multiple sources; increasing it excessively can put unnecessary load on the API server and nodes.

## 4. Reading logs from the previous container instance with `--previous`

Kubernetes manages **desired state**: if a container is meant to run continuously but its process exits and `restartPolicy` allows, kubelet can restart the container within the same Pod. In that case:

- `kubectl logs <pod> -c <container>`: logs of the **current container instance**.
- `kubectl logs <pod> -c <container> --previous`: logs of the **most recently terminated container instance**, if kubelet/runtime still retains the log copy.

```bash
# Currently running instance, which may not yet have printed the error that caused the previous crash
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 \
  -c api --tail=100 --timestamps=true

# Instance that terminated before the most recent restart
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 \
  -c api --previous --tail=200 --timestamps=true

# Equivalent short syntax
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 -c api -p
```

`--previous` is especially valuable when a container enters `CrashLoopBackOff`. Current logs may be very short or not yet produced because the process just restarted; logs from the previous instance often contain stack traces, config read errors, connection errors, or the reason the process exited.

### "Previous container" is not "previous Pod"

Distinguish three cases:

| Event | Logs with `--previous` |
| --- | --- |
| Process in container `api` exits, kubelet restarts the container in the **same Pod** | Can read the just-terminated `api` instance if logs are still retained. |
| Deployment rollout creates a **new Pod** to replace the old Pod | `--previous` on the new Pod does **not** retrieve logs of the old Pod. |
| Old Pod is deleted and logs only resided on the node | Cannot rely on `kubectl logs` to recover history of the deleted Pod. A centralized logging platform or other storage source is required. |

`--previous` is not infinite history: it cannot arbitrarily select the 2nd or 3rd past restart, nor does it guarantee data survives log rotation, container cleanup, or node failures. It also does not return the "previous Deployment revision" or "previous container image".

Do not use `-f` expecting to keep seeing future restart instances while viewing `--previous`. The previous instance has already ended; after each restart, read the corresponding logs again and check the restart count.

## 5. `CrashLoopBackOff` troubleshooting workflow

Suppose Pod `checkout-api-7d8f6b8ddc-abc12` keeps restarting container `api`. Follow this sequence:

**Step 1 — Verify the exact object and status:**

```bash
kubectl config current-context
kubectl get pod checkout-api-7d8f6b8ddc-abc12 -n shop -o wide
kubectl describe pod checkout-api-7d8f6b8ddc-abc12 -n shop
```

In the `Containers` section of `describe`, check `State`, `Last State`, `Reason`, `Exit Code`, and `Restart Count`. Events at the bottom may indicate probe failures, volume mount errors, resource shortages, or image pull errors. `CrashLoopBackOff` is a waiting state caused by the backoff mechanism between restarts, not the name of a single error.

**Step 2 — Retrieve logs before the crash:**

```bash
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 \
  -c api --previous --tail=200 --timestamps=true
```

**Step 3 — Compare with current logs:**

```bash
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 \
  -c api --tail=100 --timestamps=true
```

**Step 4 — Correlate with other containers in the same Pod:**

```bash
kubectl logs -n shop checkout-api-7d8f6b8ddc-abc12 \
  -c envoy --since=10m --timestamps=true --tail=100
```

For example: previous `api` logs state "configuration file missing" at 10:02:11; `envoy` is still running and shows no connection errors in the same time window. This data directs investigation toward `api`'s configuration and volumes, rather than prematurely blaming the Service or network. Always cross-check `describe` and workload configuration before concluding the root cause.

**Step 5 — Confirm blast radius:** if there are multiple replicas, list Pods by label and compare whether only one Pod/Node is failing or the entire Deployment is affected. When a rollout is underway, distinguish old Pods from new Pods.

## 6. Cluster practice: multiple containers and pre-restart logs

The examples below use a dedicated namespace `log-lab` and the BusyBox image. Deploy only in a learning cluster or environment where you are permitted to create resources.

### 6.1. Pod with an init container, application, and sidecar

Create the namespace:

```bash
kubectl create namespace log-lab
```

Save the following manifest as `multi-container-logs.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: multi-container-logs
  namespace: log-lab
  labels:
    app: logs-lab
spec:
  restartPolicy: Always
  initContainers:
    - name: init-config
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo 'init-config: ready'"]
  containers:
    - name: web
      image: busybox:1.36
      command:
        - /bin/sh
        - -c
        - |
          i=0
          while true; do
            echo "web: request=$i"
            i=$((i+1))
            sleep 3
          done
    - name: sidecar
      image: busybox:1.36
      command:
        - /bin/sh
        - -c
        - |
          while true; do
            echo "sidecar: heartbeat"
            sleep 5
          done
```

Deploy and read logs:

```bash
kubectl apply -f multi-container-logs.yaml
kubectl get pod multi-container-logs -n log-lab -w

kubectl logs -n log-lab multi-container-logs -c init-config
kubectl logs -n log-lab multi-container-logs -c web --tail=10
kubectl logs -n log-lab multi-container-logs -c sidecar --tail=10

kubectl logs -n log-lab multi-container-logs \
  --all-containers=true --prefix=true --timestamps=true --tail=10
```

When both containers are running, `web` logs have `request=...` lines, while `sidecar` has `heartbeat`. The `init-config` log was produced before the application containers started, and can be retrieved individually with `-c init-config` if the data is still retained.

### 6.2. Creating a controlled failing container to test `--previous`

Save the following manifest as `restart-demo.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: restart-demo
  namespace: log-lab
spec:
  restartPolicy: Always
  containers:
    - name: crash
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "crash: starting"
          echo "crash: simulated fatal error" >&2
          sleep 2
          exit 17
```

After applying, the process intentionally exits with exit code `17`. Kubelet will restart the container according to `restartPolicy: Always`, and the wait time between restarts may increase progressively:

```bash
kubectl apply -f restart-demo.yaml
kubectl get pod restart-demo -n log-lab
kubectl describe pod restart-demo -n log-lab

# Previous run: usually shows the simulated error line and process exit
kubectl logs -n log-lab restart-demo -c crash \
  --previous --tail=50 --timestamps=true

# Current run: may be very short or waiting to restart
kubectl logs -n log-lab restart-demo -c crash \
  --tail=50 --timestamps=true
```

If you run `--previous` before the container has restarted for the first time, the command may report that no previous instance was found. Wait until `Restart Count` increases and try again. In this exercise, "fatal error" is intentionally logged data for practice, not a Kubernetes incident to fix.

You can check the restart count of the single container in Pod `restart-demo`:

```bash
kubectl get pod restart-demo -n log-lab \
  -o jsonpath='{.status.containerStatuses[0].restartCount}{"\n"}'
```

**Cleanup:** after finishing, delete both Pods and the practice namespace (only when this namespace was created specifically for the exercise):

```bash
kubectl delete pod multi-container-logs restart-demo -n log-lab
kubectl delete namespace log-lab
```

## 7. Common errors and how to handle them

| Symptom | Possible cause | How to handle |
| --- | --- | --- |
| `pods "<name>" not found` | Wrong namespace, wrong name, or Pod was replaced/deleted. | Check `kubectl config current-context` and `kubectl get pods -n <ns>`; get the new Pod name. |
| Reports no container named `api` in Pod | Confused container name with Pod, image, or Deployment name. | Check `kubectl describe pod` or `.spec.containers[*].name`. |
| `--previous` cannot find previous container/logs | Container has not restarted yet, or previous instance logs were cleaned up. | Check `Restart Count` and `Last State`; check centralized logging if history is needed. |
| `CrashLoopBackOff` but current log is empty | Process exits early, is waiting to restart, or app does not write to stdout/stderr. | Try `--previous`, check events and exit code in `describe`. |
| `PodInitializing` or app has no logs yet | Init container has not finished or is failing. | Check `kubectl logs <pod> -c <init-container>` and `describe pod`. |
| Only seeing logs from one replica | Targeting a single Pod or `deployment/<name>`. | List Pods by label, then use `-l` with `--prefix`. |
| Logs missing older lines | Logs truncated by size limit, rotated, or old Pod is gone. | Narrow the time window to inspect; query centralized log store for historical data. |
| `kubectl logs` interrupted when node has issues | Kubelet/node unreachable or log data no longer on the node. | Check Pod/Node status and events; use centralized logging if available. |

### Practical operational notes

1. **Select the right cluster, namespace, and container.** Before reading logs in production, confirm the context and Pod/label scope.
2. **Limit data volume.** Prefer `--since`, `--tail`, or `--limit-bytes`, especially when fetching logs from multiple replicas.
3. **Protect sensitive information.** Logs may contain tokens, personal data, request details, or internal specifics. Only share excerpts with sensitive data redacted and according to organizational access policies.
4. **Rely on multiple signals.** Combine logs, `kubectl describe`, Events, restart count, and metrics. A single error message in logs is not enough to prove the root cause.
5. **Do not treat `kubectl logs` as long-term storage.** To investigate across rollouts or after Pod deletion, a centralized log pipeline and appropriate retention policy are required.

## 8. Quick command reference

| Need | Example command |
| --- | --- |
| View logs of one container | `kubectl logs -n ns pod -c app` |
| View multiple containers in a Pod | `kubectl logs -n ns pod --all-containers=true --prefix=true` |
| View init container logs | `kubectl logs -n ns pod -c init-config` |
| View logs before the latest restart | `kubectl logs -n ns pod -c app --previous` |
| Stream new logs | `kubectl logs -n ns pod -c app -f --tail=50` |
| Limit time and line count | `kubectl logs -n ns pod -c app --since=10m --tail=100` |
| View logs across multiple replicas | `kubectl logs -n ns -l app=my-app --all-containers=true --prefix=true --tail=50` |

An effective troubleshooting reasoning process is to identify **which Pod**, **which container**, **current or previous instance**, **which time window**, and **where the logs still exist**. These five questions help avoid confusing logs between sidecar, application, old Pod, and new Pod.

### Official Kubernetes documentation

- [`kubectl logs` — Command reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/)
- [Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/)
- [Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
