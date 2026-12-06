# Testing Health Checks, Graceful Shutdown, and Traffic Redistribution Across Replicas

An application running multiple replicas is only truly ready to serve when Kubernetes knows which replicas have finished starting, which remain healthy, and which should stop accepting requests. If health checks are misconfigured, an uninitialized Pod may receive traffic, a hung container may stay running, or the application may restart continuously during a temporary dependency failure. If Pods are stopped improperly, in-flight requests may be dropped, messages may be half-processed, or clients may encounter errors during rollouts.

This hands-on exercise builds a three-replica HTTP service, tests startup/readiness/liveness probes, observes EndpointSlices, generates load through a Kubernetes Service, intentionally causes one replica to lose readiness, tests container restarts upon liveness failure, and observes graceful shutdown. All fault-injection operations are performed inside a lab namespace on a test cluster.

## Exercise Objectives

After this lab, learners will be able to:

- Distinguish startup probes, readiness probes, and liveness probes by purpose and consequence.
- Configure a Service to route traffic only to ready endpoints.
- Observe how EndpointSlices change when a Pod is unready, deleted, or terminating.
- Verify traffic distribution across multiple replicas and understand the limitations of the test.
- Temporarily make a Pod lose readiness without triggering a container restart.
- Make a liveness probe fail and observe the kubelet restart the container.
- Verify that the application catches termination signals, rejects new requests, and completes in-flight requests.
- Observe rollouts, scaling, and drains while remaining replicas continue serving.
- Measure recovery time and identify causes when health checks or shutdown do not behave as expected.

## Operating Model

A Deployment manages Pod replicas. A Service selects Pods via a label selector and publishes endpoints through EndpointSlices. The readiness probe affects endpoint readiness status; the liveness probe determines when kubelet should restart a container; the startup probe protects slow-starting applications from premature liveness checks.

~~~mermaid
flowchart TD
    A[In-cluster client] --> B[ClusterIP Service]
    B --> C[EndpointSlice]
    C --> D{Endpoint Ready?}
    D -->|Yes| E[Pod replica 1]
    D -->|Yes| F[Pod replica 2]
    D -->|Yes| G[Pod replica 3]
    D -->|No| H[Exclude endpoint from new traffic]
    E --> I[Readiness / Liveness / Startup probes]
    F --> I
    G --> I
    I --> J[Kubelet updates Pod/container status]
~~~

The Service itself does not perform HTTP endpoint checks. Kubelet executes probes per Pod configuration; readiness status is reflected in Pod status and EndpointSlices. The cluster dataplane (such as kube-proxy or an equivalent CNI implementation) uses eligible endpoints to route traffic.

## Distinguishing the Three Probe Types

| Probe | Question | On Failure | Endpoint Design |
|---|---|---|---|
| Startup | Has the application finished initializing? | Container is restarted once failure threshold is exceeded. | Succeeds only after initialization completes, config is loaded, and listener is open. |
| Readiness | Can the application accept new requests right now? | Pod is marked NotReady; endpoint is excluded from new traffic through a standard Service. | Reflects request-serving capability, optionally accounting for essential dependencies. |
| Liveness | Is the process still functioning as needed to keep running? | Kubelet restarts the container once failure threshold is exceeded. | Checks internal process health; avoid depending on external services. |

A startup probe is useful for slow-starting applications. While the startup probe has not yet succeeded, readiness and liveness checks are not run. Once startup succeeds, the remaining probes activate as configured.

Readiness failure does not restart the container. It is a mechanism to temporarily pull a replica out of traffic while initializing, draining, or unable to serve. Liveness failure triggers a container restart; if the liveness endpoint depends on an external database, broker, or API, a dependency outage can cause all replicas to restart simultaneously.

Readiness must also be designed carefully. If a shared dependency fails, having all Pods go NotReady simultaneously can leave the Service with zero endpoints. That may be appropriate if the application cannot serve any requests; however, if the application can return degraded responses, use a cache, or fall back, overly strict readiness can wipe out all remaining useful capacity. Define "ready" according to actual business-serving capability.

## Preparing the Lab Environment

Use a test Kubernetes cluster with at least one worker node and permissions to create Namespaces, Deployments, Services, and PodDisruptionBudgets. Testing movement between nodes requires at least two suitable nodes; the main exercises do not require node failure.

Requirements:

- `kubectl` pointing to the test cluster.
- Permissions to create resources in the lab namespace.
- Ability to build and push a demo HTTP image to a registry accessible by the cluster.
- Metrics Server if you wish to inspect CPU/memory via `kubectl top`.
- Permissions to view Pods, EndpointSlices, and events.

Create the namespace:

~~~bash
kubectl config current-context
kubectl create namespace probe-lab
kubectl get namespace probe-lab
~~~

Do not run Pod deletion, probe failure, or drain operations in production namespaces. If using a shared cluster, verify the namespace and image registry before creating resources.

## Preparing the Demo Application

The demo application needs the following endpoints:

| Endpoint | Behavior |
|---|---|
| /health/startup | Returns HTTP 200 after the process finishes initialization. |
| /health/ready | Returns HTTP 200 when able to receive traffic; returns 503 when draining or paused. |
| /health/live | Returns HTTP 200 while the process is healthy; can switch to 503 to simulate an internal fault. |
| /whoami | Returns the Pod name to observe which replica handled the request. |
| /lab/ready/off?seconds=30 | Lab-only: fails readiness for the specified duration. |
| /lab/live/off?seconds=120 | Lab-only: fails liveness to observe restarts. |
| /drain | Marks the application to stop accepting new requests; called by the preStop hook. |

The `/lab/*` endpoints are for testing environments only. Do not expose them via Ingress/Gateway or leave them in production applications.

Example Go implementation:

~~~go
package main

import (
    "context"
    "fmt"
    "log"
    "net"
    "net/http"
    "os"
    "os/signal"
    "strconv"
    "sync/atomic"
    "syscall"
    "time"
)

var started atomic.Bool
var live atomic.Bool
var ready atomic.Bool
var draining atomic.Bool

func status(w http.ResponseWriter, code int, body string) {
    w.WriteHeader(code)
    _, _ = fmt.Fprintln(w, body)
}

func labDuration(r *http.Request, fallback time.Duration) time.Duration {
    seconds, err := strconv.Atoi(r.URL.Query().Get("seconds"))
    if err != nil || seconds < 1 {
        return fallback
    }
    if seconds > 300 {
        seconds = 300
    }
    return time.Duration(seconds) * time.Second
}

func main() {
    mux := http.NewServeMux()

    mux.HandleFunc("/health/startup", func(w http.ResponseWriter, r *http.Request) {
        if !started.Load() {
            status(w, http.StatusServiceUnavailable, "starting")
            return
        }
        status(w, http.StatusOK, "started")
    })

    mux.HandleFunc("/health/live", func(w http.ResponseWriter, r *http.Request) {
        if !live.Load() {
            status(w, http.StatusServiceUnavailable, "not-live")
            return
        }
        status(w, http.StatusOK, "live")
    })

    mux.HandleFunc("/health/ready", func(w http.ResponseWriter, r *http.Request) {
        if !started.Load() || !ready.Load() || draining.Load() {
            status(w, http.StatusServiceUnavailable, "not-ready")
            return
        }
        status(w, http.StatusOK, "ready")
    })

    mux.HandleFunc("/whoami", func(w http.ResponseWriter, r *http.Request) {
        if !ready.Load() || draining.Load() {
            status(w, http.StatusServiceUnavailable, "draining")
            return
        }
        _, _ = fmt.Fprintf(w, "pod=%s\n", os.Getenv("POD_NAME"))
    })

    mux.HandleFunc("/lab/ready/off", func(w http.ResponseWriter, r *http.Request) {
        if r.Method != http.MethodPost {
            status(w, http.StatusMethodNotAllowed, "POST required")
            return
        }
        ready.Store(false)
        duration := labDuration(r, 30*time.Second)
        time.AfterFunc(duration, func() {
            if !draining.Load() {
                ready.Store(true)
            }
        })
        status(w, http.StatusAccepted, "readiness disabled temporarily")
    })

    mux.HandleFunc("/lab/live/off", func(w http.ResponseWriter, r *http.Request) {
        if r.Method != http.MethodPost {
            status(w, http.StatusMethodNotAllowed, "POST required")
            return
        }
        live.Store(false)
        ready.Store(false)
        duration := labDuration(r, 120*time.Second)
        time.AfterFunc(duration, func() {
            if !draining.Load() {
                live.Store(true)
                ready.Store(true)
            }
        })
        status(w, http.StatusAccepted, "liveness disabled temporarily")
    })

    mux.HandleFunc("/drain", func(w http.ResponseWriter, r *http.Request) {
        draining.Store(true)
        ready.Store(false)
        status(w, http.StatusOK, "draining")
    })

    server := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    listener, err := net.Listen("tcp", server.Addr)
    if err != nil {
        log.Fatal(err)
    }

    go func() {
        if err := server.Serve(listener); err != nil && err != http.ErrServerClosed {
            log.Printf("http server stopped: %v", err)
        }
    }()

    if seconds, err := strconv.Atoi(os.Getenv("STARTUP_DELAY_SECONDS")); err == nil && seconds > 0 {
        time.Sleep(time.Duration(seconds) * time.Second)
    }
    started.Store(true)
    live.Store(true)
    ready.Store(true)
    log.Printf("started pod=%s", os.Getenv("POD_NAME"))

    signals := make(chan os.Signal, 1)
    signal.Notify(signals, syscall.SIGTERM, syscall.SIGINT)
    <-signals

    draining.Store(true)
    ready.Store(false)
    log.Printf("received termination signal; draining")

    // Allow endpoint and load-balancer updates to propagate before closing.
    time.Sleep(5 * time.Second)

    ctx, cancel := context.WithTimeout(context.Background(), 25*time.Second)
    defer cancel()
    if err := server.Shutdown(ctx); err != nil {
        log.Printf("graceful shutdown timed out: %v", err)
        _ = server.Close()
    }
    log.Printf("shutdown complete")
}
~~~

Build the image from this source using an organization-approved builder and registry. Example template Dockerfile:

~~~dockerfile
FROM golang:<supported-version>-alpine AS build
WORKDIR /src
COPY main.go .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /probe-demo ./main.go

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /probe-demo /probe-demo
EXPOSE 8080
ENTRYPOINT ["/probe-demo"]
~~~

Replace `<supported-version>` with an organization-supported Go version, build, and push the image. In the manifest, use a published and verified digest. If using a different image, ensure equivalent endpoints and drain behavior.

## Creating Deployment, Service, and PodDisruptionBudget

The Deployment runs three replicas. Each Pod declares dedicated startup, readiness, and liveness probes; readiness is checked frequently so endpoints update quickly. `preStop` calls `/drain`, while the application handles `SIGTERM` and waits for in-flight requests to finish.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: probe-demo
  namespace: probe-lab
  labels:
    app: probe-demo
spec:
  replicas: 3
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: probe-demo
  template:
    metadata:
      labels:
        app: probe-demo
    spec:
      terminationGracePeriodSeconds: 40
      containers:
        - name: app
          image: registry.example.net/labs/probe-demo@sha256:<approved-digest>
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: STARTUP_DELAY_SECONDS
              value: "20"
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 128Mi
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 1
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              httpGet:
                host: 127.0.0.1
                path: /drain
                port: http
                scheme: HTTP
---
apiVersion: v1
kind: Service
metadata:
  name: probe-demo
  namespace: probe-lab
spec:
  type: ClusterIP
  selector:
    app: probe-demo
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: probe-demo
  namespace: probe-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: probe-demo
~~~

Replace the image digest with the actual value. The resource requests/limits are only starting points for the demo app. `failureThreshold: 1` on readiness helps observe changes quickly in the lab; production typically needs to account for brief fluctuations and may use a higher threshold.

`STARTUP_DELAY_SECONDS=20` introduces an intentional startup window: the listener is already open, yet `/health/startup` still returns 503 for 20 seconds. The startup probe keeps retrying; readiness and liveness only start after startup succeeds. You can lower or remove this variable after completing the startup lab.

`terminationGracePeriodSeconds: 40` is the total time allotted for `preStop` and container termination. `preStop` calls `/drain` so the application transitions to NotReady. Once the hook finishes, kubelet sends `SIGTERM`; the application waits 5 seconds for endpoint updates to propagate, then calls `Server.Shutdown` with a 25-second timeout. If the grace period expires, the container may receive `SIGKILL`. Keep the sum of hook, drain, and shutdown durations below the grace period.

A `PodDisruptionBudget` with `minAvailable: 2` protects at least two Pods from voluntary disruptions via the Eviction API, such as `kubectl drain`. A PDB does not guarantee zero replica loss during a node crash, nor does it control the Deployment's rolling update strategy; a Deployment uses its own `maxUnavailable`/`maxSurge` settings.

Apply the manifest:

~~~bash
kubectl apply -f probe-demo.yaml
kubectl rollout status deployment/probe-demo -n probe-lab --timeout=180s
kubectl get deployment,pods,service,pdb -n probe-lab -o wide
~~~

Expected result: The Deployment has 3/3 available replicas, three Pods are Running/Ready, and the Service has matching endpoints. If a Pod is not Ready, inspect events and probe failures before proceeding.

## Lab 1: Verifying Startup, Readiness, and Liveness

Inspect the probes in the Pod spec and container status:

~~~bash
kubectl describe pod <pod-name> -n probe-lab
kubectl get pods -n probe-lab
kubectl get pods -n probe-lab -o jsonpath='{range .items[*]}{.metadata.name}{" ready="}{.status.containerStatuses[0].ready}{" restarts="}{.status.containerStatuses[0].restartCount}{"\n"}{end}'
~~~

Inspect Pod conditions:

~~~bash
kubectl get pod <pod-name> -n probe-lab -o jsonpath='{.status.conditions}'
~~~

Read application logs:

~~~bash
kubectl logs <pod-name> -n probe-lab -c app
~~~

Points to confirm:

- Startup probe succeeds only after the server has opened its listener and finished initialization.
- Readiness probe returns 200 when the Pod is able to serve.
- Liveness probe checks whether the process is still healthy without depending on external databases or APIs.
- A single readiness failure does not restart the container.
- A sequence of liveness failures exceeding `failureThreshold` causes kubelet to restart the container.

`failureThreshold × periodSeconds` is only an estimate of detection time once the probe begins running; actual timing also depends on probe scheduling, timeouts, and kubelet. The startup probe likewise caps startup duration at `periodSeconds × failureThreshold` once checks begin.

## Lab 2: Observing EndpointSlice and Traffic Distribution

List endpoints of the Service:

~~~bash
kubectl get endpointslice -n probe-lab -l kubernetes.io/service-name=probe-demo -o wide
kubectl get endpointslice -n probe-lab -l kubernetes.io/service-name=probe-demo -o yaml
~~~

Check Pod addresses and nodes:

~~~bash
kubectl get pods -n probe-lab -l app=probe-demo -o wide
~~~

Create a client in the same namespace and send multiple requests through the Service's ClusterIP DNS:

~~~bash
kubectl run traffic-client -n probe-lab \
  --image=curlimages/curl:8.10.1 \
  --restart=Never \
  --command -- sh -c '
    for i in $(seq 1 40); do
      curl -sS -H "Connection: close" http://probe-demo/whoami
    done
  '
~~~

Read the results:

~~~bash
kubectl logs traffic-client -n probe-lab
kubectl get pod traffic-client -n probe-lab
~~~

Expected result: responses contain names from multiple Pods. An exact equal split across the three replicas is not required. Service routing typically selects a backend per flow/connection; a single HTTP keep-alive connection can send many requests to the same Pod. The `Connection: close` header in this test closes each connection after the response to create multiple new flows.

This test does not prove an evenly split per-request load-balancing algorithm. Results also depend on the dataplane, connection count, session affinity, HTTP proxies, ingress/gateway, and how clients manage connections. Do not use `kubectl port-forward service/...` to draw conclusions about production traffic distribution because port-forward does not represent the Service dataplane path.

To inspect the Ready endpoint count, read the `conditions.ready` field of the EndpointSlice. Terminating endpoints may still appear in the EndpointSlice with their own condition; typically terminating endpoints have `ready: false`, unless `publish-not-ready-addresses` is configured. Do not simply count endpoint address lines while ignoring conditions.

## Lab 3: Making One Replica Lose Readiness

Select a specific Pod:

~~~bash
kubectl get pods -n probe-lab -l app=probe-demo -o wide
~~~

Open a port-forward to that Pod in one terminal:

~~~bash
kubectl port-forward -n probe-lab pod/<pod-name> 18080:8080
~~~

In another terminal, confirm current health and then disable readiness for 30 seconds:

~~~bash
curl -i http://127.0.0.1:18080/health/ready
curl -i -X POST 'http://127.0.0.1:18080/lab/ready/off?seconds=30'
~~~

Observe the Pod and EndpointSlice:

~~~bash
kubectl get pods -n probe-lab -w
kubectl get endpointslice -n probe-lab -l kubernetes.io/service-name=probe-demo -o yaml
~~~

While readiness is disabled:

- The Pod stays Running.
- The container/Pod `ready` flag becomes `false`.
- The endpoint is not selected for new traffic via a standard Service.
- Restart count does not increase solely due to readiness probe failure.
- After about 30 seconds, the demo app re-enables readiness and the Pod can become a Ready endpoint after the next successful probe.

Send traffic through the Service again while one Pod is NotReady. New requests should be served by the remaining Ready replicas. Stop port-forward with Ctrl+C.

If the Pod still receives new traffic, inspect the Service selector, EndpointSlice conditions, dataplane/CNI, and check whether the client is calling the Pod IP directly or reusing an existing connection. Removing an endpoint from a Service cannot cancel requests already sent over an active connection.

## Lab 4: Making Liveness Fail and Observing Restart

Choose another Pod or reuse the Pod after readiness has recovered. Open a port-forward to that Pod and trigger liveness failure:

~~~bash
kubectl port-forward -n probe-lab pod/<pod-name> 18080:8080
~~~

~~~bash
curl -i -X POST 'http://127.0.0.1:18080/lab/live/off?seconds=120'
~~~

Watch status and restart count:

~~~bash
kubectl get pod <pod-name> -n probe-lab -w
kubectl describe pod <pod-name> -n probe-lab
kubectl get pods -n probe-lab -o wide
~~~

The liveness probe runs every 10 seconds with a 2-second timeout and requires three consecutive failures. Kubelet restarts the container once the failure condition is confirmed. Because the demo app disables liveness for 120 seconds, the container is typically restarted before the recovery timer finishes.

For Pods managed by a Deployment, the Pod name can remain the same when only the container inside the Pod restarts; the restart count increments and the container ID changes. If the Pod is deleted/replaced, the new Pod name will differ. Distinguish container restarts from Pod replacement when reading results.

Do not use liveness probes to detect a shared database outage. If the database goes down, liveness across all replicas should still succeed while processes remain alive; readiness can reflect serving capability according to application policy.

## Lab 5: Testing Graceful Shutdown

Graceful shutdown lets an application stop accepting new requests and complete in-flight requests before the container exits. When a Pod is deleted, Kubernetes starts termination, updates endpoint status, and runs the `preStop` hook if defined. Once the hook finishes, kubelet sends `SIGTERM` to the process. The container receives `SIGKILL` if it exceeds the termination grace period.

In the lab manifest:

1. `preStop` calls `/drain`, switching readiness to false.
2. The application rejects new requests to `/whoami`.
3. Kubelet sends `SIGTERM` after `preStop` finishes.
4. The application sleeps 5 seconds for endpoint/dataplane updates to propagate.
5. `http.Server.Shutdown` stops accepting new connections and waits for in-flight requests to complete, up to 25 seconds.
6. If total time exceeds 40 seconds, kubelet may forcefully terminate the container.

Stream logs from a Pod and then delete that Pod in the lab namespace:

~~~bash
kubectl logs -f <pod-name> -n probe-lab -c app
~~~

In another terminal:

~~~bash
kubectl delete pod <pod-name> -n probe-lab
kubectl get pods -n probe-lab -w
kubectl get endpointslice -n probe-lab -l kubernetes.io/service-name=probe-demo -o yaml
~~~

Expected result:

- The old Pod enters `Terminating` state.
- `preStop` calls `/drain` and the application transitions to NotReady.
- Deployment/ReplicaSet creates a replacement Pod to maintain the desired replica count.
- The Service continues routing new traffic to the remaining Ready endpoints.
- Application logs record the termination signal and `shutdown complete`.
- In-flight requests have time to complete within the grace period.

`kubectl delete pod` requests graceful deletion by default; this does not simulate a node power loss or immediate `SIGKILL`. Testing abrupt failure requires a dedicated fault-injection exercise in a test environment.

### Creating a Long Request to Observe Draining

To test in-flight requests, you can add a lab endpoint such as `/work?seconds=15` to the demo application: the handler sleeps for the requested duration and then returns a response. Send a long request via port-forward or the Service, then delete the Pod handling the request. If the request hits the terminating Pod, verify that it completes before the process exits. Outcomes depend on client connections, when the endpoint is removed, and routing mechanics; repeat several times and note any cases where requests drop.

In real applications, graceful shutdown also needs to handle HTTP keep-alive, HTTP/2, WebSockets, streaming, background workers, and message consumers. Go's `Server.Shutdown` waits for standard HTTP requests but does not automatically manage arbitrary goroutines or non-HTTP protocols; the application must stop workers and wait for them to finish.

## Lab 6: Rollout and Traffic Distribution Across Version Changes

The Deployment uses `RollingUpdate` with `maxUnavailable: 0` and `maxSurge: 1`. When updating the image to a new version, the controller creates a new Pod; the Pod is only counted as available after becoming Ready and satisfying `minReadySeconds`. Only then does the controller scale down old Pods according to the strategy.

You can trigger a rollout by updating the image to a new release digest:

~~~bash
kubectl set image deployment/probe-demo \
  app=registry.example.net/labs/probe-demo@sha256:<new-approved-digest> \
  -n probe-lab

kubectl rollout status deployment/probe-demo -n probe-lab --timeout=180s
kubectl rollout history deployment/probe-demo -n probe-lab
~~~

During the rollout, send traffic through the Service and record:

- How many Pods are Ready at each point in time?
- Do new Pods receive traffic only after their readiness probe succeeds?
- Do old Pods transition to NotReady before their processes stop?
- Are there any 5xx responses or connection resets?
- Is there enough capacity for `maxSurge`?
- Does the rollout stall due to startup/readiness probes, quotas, or scheduling?

If you need to roll back the Deployment:

~~~bash
kubectl rollout undo deployment/probe-demo -n probe-lab
kubectl rollout status deployment/probe-demo -n probe-lab
~~~

A Deployment rollback only restores the workload's revision if that revision still exists. It does not roll back database schemas, message formats, or side effects that have already occurred.

## Lab 7: Scaling and Checking PodDisruptionBudget

Scale up replicas:

~~~bash
kubectl scale deployment/probe-demo --replicas=5 -n probe-lab
kubectl rollout status deployment/probe-demo -n probe-lab
kubectl get pods -n probe-lab -l app=probe-demo -o wide
~~~

Scale back down to three replicas:

~~~bash
kubectl scale deployment/probe-demo --replicas=3 -n probe-lab
kubectl get pods -n probe-lab -w
~~~

Observe whether terminated Pods execute `preStop`, transition readiness, and shut down in proper sequence. Scaling performed by the Deployment controller is not constrained in the same way as voluntary eviction under a PDB; PDBs primarily protect supported eviction operations.

If the test cluster has a dedicated lab node and sufficient capacity, you can test draining a node hosting one Pod:

~~~bash
kubectl get pods -n probe-lab -o wide
kubectl drain <lab-node> --ignore-daemonsets
~~~

The drain may be blocked by the PDB if at least two Available Pods cannot be maintained. Only run this on a designated test node; do not use force or bypass eviction to override the PDB in this exercise. After testing, if the node remains in service:

~~~bash
kubectl uncordon <lab-node>
~~~

A PDB does not protect against node crashes, power loss, kernel panics, or any involuntary disruption. Neither does it replace topology spread, replica counts, and capacity planning.

## Reading Status When Outcomes Differ from Expectations

| Symptom | What to Check |
|---|---|
| Pod Running but NotReady | Readiness endpoint, app initialization, dependencies, and Pod conditions. |
| Pod restarts continuously | Liveness/startup failures, exit codes, OOMKilled, and container logs. |
| New Pod receives no traffic | Readiness, Service selector, EndpointSlice conditions, and network dataplane. |
| Only one Pod receives most requests | Connection reuse, flow count, session affinity, client behavior, and proxies. |
| Request errors during rollout | Grace period, preStop, readiness, in-flight requests, maxSurge, and capacity. |
| Pod stuck in Terminating too long | preStop hook, finalizers, volume unmounting, app shutdown, and grace period. |
| Drain blocked | PDB status, Available Pod count, and node selectors/affinity. |
| Liveness restarts all replicas | Liveness depends on a shared dependency or timeout is too short. |

Helpful commands:

~~~bash
kubectl describe pod <pod-name> -n probe-lab
kubectl logs <pod-name> -n probe-lab -c app --previous
kubectl get events -n probe-lab --sort-by=.metadata.creationTimestamp
kubectl get endpointslice -n probe-lab -l kubernetes.io/service-name=probe-demo -o yaml
kubectl get pdb -n probe-lab
kubectl top pods -n probe-lab
~~~

`--previous` retrieves logs from the previous container instance if still retained by kubelet. `kubectl top` requires Metrics Server; missing metrics do not mean the Pod is inactive.

## Result Recording Table

Record results for each test run to compare across configurations:

| Test | Initial State | Action | Results to Record |
|---|---|---|---|
| Startup | Newly created Pod | Monitor startup probe | Startup duration, number of probe failures before success. |
| Readiness | Three Ready replicas | Disable readiness on one Pod | Pod stays Running, restart count unchanged, Ready endpoints decrease. |
| Liveness | Ready Pod | Disable liveness on one Pod | Container restarts, restart count increments, Pod returns to Ready. |
| Load distribution | Three Ready endpoints | Send multiple new connections | Number of distinct Pods receiving requests, observed distribution. |
| Graceful shutdown | Three Ready replicas | Delete one Pod | preStop, SIGTERM, drain duration, and request errors. |
| Rollout | Old version serving | Update image | Rollout duration, Available replicas, and error rate. |
| PDB/drain | Three Ready replicas | Drain test node | Whether eviction succeeded or was blocked, remaining Available replicas. |

Measure elapsed time from action start until Pod NotReady, container restart, replacement Pod Ready, and Service stabilization. If HTTP metrics are available, record request rate, error ratio, p95/p99 latency, and number of reset requests during the test window.

## Completion Criteria

- [ ] Deployment has three Ready replicas and Service has three Ready endpoints.
- [ ] Startup probe protects the initialization phase.
- [ ] Readiness failure removes a Pod from new traffic without restarting the container.
- [ ] Liveness failure restarts the container after the configured failure count.
- [ ] Multiple new connections can be served by multiple replicas; exact even splitting is not required.
- [ ] `preStop` marks the application NotReady and `SIGTERM` triggers graceful shutdown.
- [ ] In-flight requests are handled within the grace period as designed.
- [ ] Rollout maintains sufficient Available replicas per the chosen strategy.
- [ ] PDB and drain behavior are observed and their limitations accurately understood.
- [ ] Logs, events, and measurements are captured to explain any discrepancies.

## Lab Cleanup

After saving your results, delete the lab namespace to remove the Deployment, Service, PDB, and client Pod:

~~~bash
kubectl delete namespace probe-lab
~~~

Run this command only after confirming the context and namespace belong to the lab environment and hold no data or resources that must be preserved.

## Key Takeaways

Startup probes protect slow-starting applications; readiness probes control whether a Pod receives new traffic; liveness probes control whether a container needs to be restarted. Services distribute traffic to eligible endpoints, though they do not guarantee an even split per HTTP request because connection reuse, session affinity, and dataplane behavior affect distribution.

When a Pod terminates, `preStop`, EndpointSlice updates, `SIGTERM`, and application shutdown must coordinate within the termination grace period. Applications must stop accepting new requests, complete in-flight requests, and shut down workers safely. Deployment rollout strategies govern replica updates; PDBs guard certain voluntary disruptions via the Eviction API and do not prevent node failures. Always verify behavior using live traffic, endpoint conditions, logs, events, and recovery measurements in a test namespace.
