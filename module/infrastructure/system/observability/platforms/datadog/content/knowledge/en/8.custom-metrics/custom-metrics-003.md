# Using Unix Domain Sockets and Origin Detection When Supported

In containerized systems, an application may successfully send a custom metric yet the metric still lacks information about the workload that produced it. A working transport path and an accurate sender identity are two separate outcomes that must be verified independently. This lesson explains how to send DogStatsD over a Unix Domain Socket (UDS), then verify tag enrichment from a container or pod.

After this lesson, you will be able to choose UDS for an appropriate deployment model, configure both ends of the socket, troubleshoot permission and mount errors, and explain why switching from UDP to UDS is not enough on its own to identify the sender accurately. The examples use a Linux test environment and metric names starting with `learning.uds.`.

## 1. Where Does UDS Sit in the Data Flow?

DogStatsD is the metric-receiving component of the Agent. The client in the application creates messages; DogStatsD receives, processes, and forwards the data through the Agent's submission pipeline to Datadog. UDS changes the transport segment from the application to the Agent, while dashboards and monitors still query the metrics once they enter the platform.

```mermaid
flowchart LR
    A["Application: create metric and business tags"] --> B["DogStatsD client"]
    B -->|"Datagram via local socket"| C["DogStatsD in Agent"]
    M["Container or pod metadata"] -->|"Enrich tags when origin is detected"| C
    C --> D["Agent submission pipeline"]
    D --> E["Datadog: query, dashboard, monitor"]
```

UDS uses a socket path on the machine instead of an IP and port pair. DogStatsD has supported UDS since Agent 6; this transport is local to the host and is not supported on Windows. Therefore, an application on node A cannot use a socket located solely on node B. [DogStatsD over Unix Domain Socket](https://docs.datadoghq.com/extend/dogstatsd/unix_socket/).

For example, two containers can share visibility into a directory mounted from the host:

```text
Linux Host
└── /var/run/datadog/
    └── dsd.socket
         ↑ Agent creates and listens
         ↑ application sends messages
```

This is not a regular file for the application to open and append lines using standard file-write operations. The client must use a socket type supported by DogStatsD. In this lesson, that is datagram UDS; do not switch to stream just because both use a filesystem path.

## 2. Choose the Transport Path by Deployment Model

| Deployment question | UDS fits when | What must be verified |
|---|---|---|
| App runs directly on a Linux host | A local Agent exists and the socket is reachable | Correct path, permissions for the account running the app |
| Agent and app are in two containers | Same host and both mount the socket directory | Both container paths point to the same host directory |
| Kubernetes using a per-node Agent | App Pod accesses the socket on its current node | Agent is present on the node, policy allows the required volume |
| Agent runs as a sidecar | Containers can share a socket volume | How the volume is shared and the origin detection method in that environment |
| App needs to send to an Agent on another machine | A network transport is required | Do not use a local socket path to replace inter-machine connectivity |
| Platform restricts namespaces or host volumes | Choose only after checking supported capabilities | Do not mechanically copy a Linux host config to serverless |

When evaluating an option, document both the transport path and how identity is attached. For example: "UDS to same-node Agent, `env` and `service` tags sent by the app, Kubernetes tags enriched by origin detection." This description helps operators know where to look for evidence if a metric is missing tags.

UDS can reduce local transmission overhead and provide better send-error feedback than UDP. That does not turn a metric into a transaction with confirmed persistence in Datadog. Do not treat a successful send-call return as the sole proof for the entire flow.

## 3. Configure the Agent on a Linux Host

Assume the Agent is installed, connected to the right organization, and you have configuration admin rights in the lab environment. First check the existing configuration; some installation methods enable the socket by default. Do not add duplicate keys to the same file.

Target configuration snippet in `datadog.yaml`:

```yaml
use_dogstatsd: true
dogstatsd_socket: /var/run/datadog/dsd.socket
```

The parent directory must exist and allow the Agent service account to create the socket. After changing configuration, restart the Agent using the service manager for your installation. The Agent creates the socket endpoint; do not create a regular file named `dsd.socket` as a substitute.

The `dogstatsd_socket` and `dogstatsd_origin_detection` keys belong to DogStatsD configuration. Another socket key, `dogstatsd_stream_socket`, is for stream sockets and is not the endpoint used by the datagram examples in this lesson. [Example Agent configuration on Linux](https://github.com/DataDog/datadog-agent/blob/main/pkg/config/example/datadog-agent_linux.yaml.example).

On Linux with GNU tools, you can inspect object type and permissions with:

```bash
stat -c '%F %A %U:%G %n' /var/run/datadog
stat -c '%F %A %U:%G %n' /var/run/datadog/dsd.socket
sudo datadog-agent status
```

Inspect from the perspective of the account actually running the application, not only from an administrative account. The Agent may be able to create the socket while the application still lacks permission to traverse the parent directory or send to the socket. With containers, also check UID/GID and runtime security policies.

Do not use `chmod 777` as a default setup step. Determine the appropriate group or permission mechanism, keep that change in deployment configuration, and re-verify after restarting the Agent. Permissions on a temporary socket may differ from those applied when the endpoint is recreated.

## 4. Send a Metric Using the Go Client

The example below uses the `github.com/DataDog/datadog-go/v5/statsd` module. Your project should declare a library version approved by operations. The path in the address is the path **as seen from the application process**.

```go
package main

import (
    "log"

    "github.com/DataDog/datadog-go/v5/statsd"
)

func main() {
    client, err := statsd.New("unix:///var/run/datadog/dsd.socket")
    if err != nil {
        log.Printf("Failed to initialize DogStatsD client: %v", err)
        return
    }
    defer client.Close()

    tags := []string{
        "env:lab",
        "service:checkout-worker",
        "version:uds-demo-1",
        "transport_test:socket",
    }

    if err := client.Gauge("learning.uds.queue_depth", 7, tags, 1); err != nil {
        log.Printf("Failed to send test gauge: %v", err)
    }

    if err := client.Flush(); err != nil {
        log.Printf("Failed to flush test data: %v", err)
    }
}
```

The Go client supports `unix:///...` addresses. When initialized with an empty address, the client can read the endpoint from `DD_DOGSTATSD_URL`, which is convenient when the same application image is deployed across multiple environments. [Go client guide](https://github.com/DataDog/datadog-go/blob/master/README.md).

The example uses an explicit address so the endpoint is easy to see. If you switch to reading an environment variable, pick one clear source of truth; avoid both hardcoding an address and expecting the environment variable to override it. Also do not assume every language library uses the same variable name or precedence rules.

`Gauge` and `Flush` can return errors; `Flush` pushes pending data held in the client. It does not confirm that Datadog has stored or indexed the metric. In a long-running service, reuse the client and manage closing it within the application lifecycle rather than creating a new client per request. [Go client interface](https://github.com/DataDog/datadog-go/blob/master/statsd/statsd.go).

In a short test program, flushing helps separate "process exited too early" from socket problems. On a real request path, do not add a synchronous flush after every metric; doing so can push collection work into low-latency request handling.

## 5. Share the Socket Directory in Docker

Treat the following table as a contract between the two containers:

| Component | Sample value | Role |
|---|---|---|
| Agent: environment variable | `DD_DOGSTATSD_SOCKET=/var/run/datadog/dsd.socket` | Endpoint the Agent listens on inside the Agent container |
| Agent: volume | Host `/var/run/datadog` to container `/var/run/datadog`, read-write | Create and replace the socket |
| Application: volume | Same host directory to `/var/run/datadog`, read-only per supported model | See the endpoint without managing Agent files |
| Go client if reading env var | `DD_DOGSTATSD_URL=unix:///var/run/datadog/dsd.socket` | Select endpoint inside the application container |

You must mount the **parent directory**, rather than bind-mounting only the socket file. The Agent can replace the socket on restart; mounting the directory lets the application see the new endpoint. [UDS setup for Docker](https://docs.datadoghq.com/extend/dogstatsd/unix_socket/#setup).

An easily overlooked mistake is mounting host `/var/run/datadog` to `/sockets` in the app while still configuring the client to send to `/var/run/datadog/dsd.socket`. The two containers do not have to use the same internal path; if they differ, the client address must match its own path.

A volume mounted read-only does not by itself prove the application has permission to send. Socket and directory permissions, along with OS and runtime constraints, still apply. Test inside the application container as the exact account running the program; seeing the socket from the host is not enough.

Once the socket works, try restarting the Agent in the lab and sending metrics again from the still-running application. Observe client errors, recovery time, and data in Datadog. This test catches wrong mounts or older libraries that handle recreated endpoints poorly.

## 6. Kubernetes: The Socket Must Belong to the Right Node

With a DaemonSet Agent, an application Pod must use the Agent on the node where that Pod is running. A load-balanced Kubernetes Service does not substitute for the local socket-sharing requirement.

Example values snippet for a Datadog Helm chart supporting these keys:

```yaml
datadog:
  useHostPID: true
  dogstatsd:
    useSocketVolume: true
    socketPath: /var/run/datadog/dsd.socket
    hostSocketPath: /var/run/datadog
    originDetection: true
    tagCardinality: low
```

This is an addition to an existing Agent configuration, not a complete installation manifest. Verify the keys against your chart version. Current charts use `datadog.useHostPID`; the older `datadog.dogstatsd.useHostPID` key is marked deprecated. [Official Datadog Helm chart values](https://github.com/DataDog/helm-charts/blob/main/charts/datadog/values.yaml).

Example workload Pod template snippet so the application sees the host directory:

```yaml
spec:
  template:
    spec:
      containers:
        - name: checkout-worker
          image: registry.example.com/checkout-worker:uds-demo-1
          env:
            - name: DD_DOGSTATSD_URL
              value: unix:///var/run/datadog/dsd.socket
          volumeMounts:
            - name: dogstatsd-socket
              mountPath: /var/run/datadog
              readOnly: true
      volumes:
        - name: dogstatsd-socket
          hostPath:
            path: /var/run/datadog
            type: Directory
```

Replace the sample image with an image containing the appropriate program and client. This snippet assumes the directory has already been created by the Agent on the node and that the client actually reads `DD_DOGSTATSD_URL`. The Go example in the previous section uses an explicit address and therefore does not need this environment variable.

Do not set `hostPID: true` on every application workload to handle detection. In the Agent's process-based mechanism, access to the process namespace belongs on the Agent side. If cluster policy forbids that deployment approach, choose another supported mechanism and verify actual capability; do not treat extra privileges as something you can bypass automatically.

A Pod's `emptyDir` does not share data with a DaemonSet Agent in another Pod. `emptyDir` is only suitable when the containers sharing the socket reside in the same Pod and have matching volume configuration, such as an explicitly designed sidecar model.

## 7. Two Origin Detection Mechanisms to Distinguish

"Origin detection" is finding the source that produced a metric so the Agent can attach matching tags. That source is typically a container or pod, not the end user of a request.

| Mechanism | What does the Agent rely on? | Important condition |
|---|---|---|
| Detection on the UDS receiver side | Sender process info and container metadata accessible to the Agent | `dogstatsd_origin_detection` and appropriate process visibility for the Agent |
| Detection from client-supplied info | Container ID, cgroup info, or origin data provided by the client | Client supports it and Agent allows using client-supplied origin info |
| Tags declared by the application | E.g., `service:checkout-worker`, `operation:consume` | App sends the right tags; this is direct declaration, not proof that the container was inferred |

In the UDS receiver-side mechanism, `DD_DOGSTATSD_ORIGIN_DETECTION` corresponds to `dogstatsd_origin_detection`. When the Agent runs in a container, configuration docs require access to the host PID namespace for this model. The client-supplied origin mechanism uses a different option: `dogstatsd_origin_detection_client`, corresponding to `DD_DOGSTATSD_ORIGIN_DETECTION_CLIENT`. The two names look similar but are not interchangeable. [Origin detection options in Agent config](https://github.com/DataDog/datadog-agent/blob/main/pkg/config/example/datadog-agent_linux.yaml.example).

With modern clients, origin info can be inferred from cgroups. Kubernetes also supports passing the Pod UID via `DD_ENTITY_ID` or information injected by the Admission Controller via `DD_EXTERNAL_ENV`. This capability depends on both client and Agent; enabling client-side origin emission does not automatically enable the corresponding handling on the Agent. [Origin detection in DogStatsD](https://docs.datadoghq.com/extend/dogstatsd/#origin-detection).

For clear operations, write down an evidence chain:

1. Which container did the app send from?
2. Did the client emit origin info, or did the Agent detect from the sending process?
3. Does the Agent have metadata for that container?
4. Which tags will be added at the chosen cardinality level?
5. Do the metrics actually received carry those tags?

The `service` tag can appear simply because the application sent it directly. Therefore, seeing `service:checkout-worker` does not prove the Agent identified the container. Pick an environment-generated tag and reconcile it against the workload.

Similarly, origin detection does not automatically know which customer, order, or tenant a request belongs to. Those must be designed at the application layer; avoid putting unbounded identifiers into aggregated metric tags.

## 8. Transport and Identity Test

Use two lab workloads, such as `checkout-worker` and `payment-worker`, both sending `learning.uds.queue_depth`. Each workload sends a different `service` tag, different gauge value, and a fixed tag `transport_test:socket`.

### Step 1: Confirm the Endpoint from the App Side

Check the path inside the application container and run a test client under the same account as the service. Record any socket errors. Do not use a send from the host to conclude the application container has the same permissions.

### Step 2: Confirm the Agent Receives Messages

Inspect the DogStatsD section of `datadog-agent status`, Agent logs, and diagnostic info available in your version. Compare before and after emitting test data. An increasing total message count proves traffic reached the Agent; it does not prove every metric was well-formed or every source was tagged.

If you need to separate client errors from endpoint errors, you can use a `netcat` build that supports UDS datagrams in the lab:

```bash
printf '%s' 'learning.uds.probe:1|g|#env:lab,service:socket-probe' |
  nc -U -u -w1 /var/run/datadog/dsd.socket
```

Options depend on the `netcat` version. Sending from a shell only proves the origin is that test process; to test container detection, run the test from the exact container under investigation. [Test UDS with netcat](https://docs.datadoghq.com/extend/dogstatsd/unix_socket/#test-with-netcat).

### Step 3: Confirm Data in Datadog

Select the right organization and a time range covering when metrics were emitted. In Metrics Explorer, start with the metric name and minimal filters:

```text
avg:learning.uds.queue_depth{env:lab,transport_test:socket} by {service}
```

Then inspect the tags actually available. Pick an environment tag matching your deployment model, such as `kube_namespace`, `kube_container_name`, or a configured workload-extracted tag. Only group by tags confirmed to be present.

### Step 4: Confirm No Misattributed Origins

Reconcile values, services, and metadata with each workload. If both workloads report the same container tag, check how the client supplies the ID, whether the client was initialized before forking processes, whether the endpoint is the Agent on the same node, and whether metadata matches.

In Kubernetes, cardinality level determines which tags are added. For example, `kube_namespace` is `low`, while `pod_name` is `orchestrator` and `container_id` is `high`. Not seeing `pod_name` at `low` is not enough to conclude detection failed. [Kubernetes Tag Extraction](https://docs.datadoghq.com/containers/kubernetes/tag/).

## 9. Distinguish Symptoms to Isolate Faults

| Symptom | Hypothesis to check | Next evidence |
|---|---|---|
| Socket not found | DogStatsD has not created the endpoint, wrong path, or missing mount | Agent config, volume type, paths from both containers |
| Socket exists but permission denied | UID/GID, directory permissions, socket permissions, or runtime policy | Test as app account, check OS/runtime logs |
| Connection refused after restart | Stale endpoint, Agent not listening again yet, or client not recovering | Directory mount type, Agent readiness timing, client version |
| No send errors but metric missing | Client still buffering, data not yet processed, wrong target or query time | Flush in lab, Agent status, submission logs, and filters |
| Metric appears, missing container tags | Mechanism not enabled, missing metadata, mismatched namespace | Both origin detection options, client info, Agent metadata |
| Metric missing specifically `pod_name` | Tag cardinality level does not include that tag | Compare tag list against low/orchestrator/high |
| Some sources lose metrics under high load | Full queues, dropped packets, Agent under-resourced, or oversized messages | Client telemetry, Agent resources, before/after counts |
| Wrong or multi-valued service tag | Inconsistent app and environment declarations | Direct tags, global tags, metadata of detected container |

Keep investigation layered: endpoint → permissions and mounts → message → Agent receives → Agent forwards → Datadog has data → identity is right. This prevents changing tag cardinality to fix what is actually a wrong socket path.

An existing socket is only evidence of a filesystem object. A successful send call is only evidence at the client stage. A chart showing points is only evidence that data matched the query. Concluding "the pipeline works properly" requires linking this evidence to the same workload and the same test window.

## 10. Performance and Data Loss Still Need Observation

At high load, UDS can still encounter full queues or slow receiver processing. Before tuning buffers, maintain a repeatable test load and record call rates, tag counts, Agent resources, client errors, and packet-loss metrics.

The official client provides buffering and telemetry options. Metrics such as `datadog.dogstatsd.client.packets_sent`, `datadog.dogstatsd.client.packets_dropped`, and the `client_transport:uds` tag—when supported and enabled by the library—help inspect the emission stage. Increasing buffers can raise memory usage; measure rather than treating it as a fix-all. [High-throughput metric submission](https://docs.datadoghq.com/extend/dogstatsd/high_throughput/).

Do not define success merely as "no exceptions." With asynchronous sending, errors may appear in telemetry or logs rather than at the metric call itself. Also consider the case where a broken collection path prevents the client's own telemetry from reaching Datadog.

If switching from UDP to UDS, keep a small baseline test before increasing load. Compare the same source, metric name, and tagging rules; changing transport, client, metric type, and tags all at once makes it very hard to explain what caused any difference.

## 11. Origin Detection and Tag Cost

Accurate origin detection helps isolate issues by workload, but adding per-instance identifiers can create many more time series. Separate the need to "know which application is failing" from "keep every container ID on every metric long-term."

Hypothetically, consider three services, two environments, and one metric. If each service has multiple churning replicas, adding a container ID tag prevents replicas from aggregating into the same stable tag set. This illustrates series growth, not a billing formula.

A practical design might use `env`, `service`, and `operation` with finite values for overview dashboards. When instance-level investigation is needed, use supported tag sets weighed against operational needs. Do not set everything to `high` just to surface a tag whose origin you have not traced.

Cardinality decisions should be checked with real data: which tags were added, which combination counts grew, and which dashboards or monitors actually use them. After rollout, watch both troubleshooting effectiveness and custom metric volume changes; switching to UDS does not automatically reduce series created by tag design.

## 12. Repeatable Lab Exercise

Prepare a Linux host or lab cluster with a running Agent. Only modify configuration in an authorized test environment.

1. Record the Agent version, client version, host/container model, and socket path seen by the application.
2. Enable or verify the UDS endpoint; check object type and permissions.
3. Emit a test gauge from the application and locate the metric via `env:lab`.
4. Confirm app-sent tags appear, then separately verify environment-added tags.
5. Run a second sender with a different service and value; reconcile data from both sources.
6. Restart the Agent in the lab, continue emitting metrics, and record recovery behavior.
7. Deliberately introduce an error using a wrong socket path on one test source; confirm where the error is observed.
8. Restore the correct config, send again, and prove both transport and origin identity recovered.

Record lab results in a short table:

| Evidence | Details to save |
|---|---|
| Endpoint configuration | Paths in Agent and in application |
| Platform conditions | Same host/node, mount setup, run account |
| Test send | Timestamp, metric name, value, service |
| Origin detection | Mechanism used, expected tags, and actual tags |
| Recovery | Result after Agent restart and after fixing wrong path |
| Limitations | Tags absent at chosen cardinality level or features unsupported by environment |

Do not include API keys in the report. An application sending via local DogStatsD does not need the Agent's API key just to emit the metrics in this exercise.

## 13. Self-Check Questions

- Why can bind-mounting a single socket file work initially and then break after an Agent restart?
- Does the endpoint existing on the host prove a container process can access it?
- How does `DD_DOGSTATSD_ORIGIN_DETECTION` differ from `DD_DOGSTATSD_ORIGIN_DETECTION_CLIENT`?
- Why does seeing the `service` tag not prove origin detection is working?
- If a metric has `kube_namespace` but lacks `pod_name`, what should you check before concluding there is an error?
- When neither the Agent nor the app reports errors yet the metric is absent in Datadog, which hops will you inspect?
- Why can increasing cardinality improve troubleshooting while also increasing custom metric volume?
- On a platform that disallows host PID namespaces or host volumes, what support must you verify before selecting a solution?

An operable configuration must clearly answer three things: which endpoint the application sends to, what information the Agent uses to detect origin, and what evidence confirms the metric carries the right tags in Datadog.