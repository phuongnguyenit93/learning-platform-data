# Standardizing Images, Stop Signals, and Health Checks

When moving an application into Kubernetes, the operations team needs to ensure three things happen consistently: every environment runs the same identified image version, the application can stop without dropping in-flight requests, and the cluster accurately detects when a container has started, is ready to receive traffic, or has genuinely failed.

These three aspects relate directly to workload lifecycle. The image determines which software runs; stop signals determine how the workload leaves the cluster; probes provide signals so the orchestrator can decide whether to send traffic or restart a container. If any of the three is misconfigured, a rollout can cause disruptive errors even if the image runs fine on a developer machine.

This lesson places these decisions in the context of migrating applications to a container orchestration platform: standardizing how images are packaged and released, implementing graceful shutdown, and then declaring health checks so Kubernetes manages Pods according to the application's actual state.

## Learning Objectives

After this lesson, learners can:

- Explain why immutable images should be released and why the same artifact should be used across environments.
- Establish an image convention that is traceable with appropriate versioning, provenance, and security configuration.
- Describe the sequence Kubernetes uses to terminate a Pod and the roles of SIGTERM, preStop, and the termination grace period.
- Distinguish startup probes, readiness probes, and liveness probes, and choose suitable check conditions for each type.
- Configure a Deployment with appropriate images, probes, and termination policy for an HTTP application.
- Inspect rollouts and diagnose cases where images fail to pull, Pods stay NotReady, or containers repeatedly restart.

## 1. Standardizing Application Images

### 1.1. The Image Is the Released Artifact

A container image packages the program, runtime, and libraries needed to run an application. When deploying across multiple environments, the image should be treated as the artifact of a single build. Environment configuration such as service addresses, log levels, feature flags, and credentials is supplied at runtime via ConfigMaps, Secrets, or an equivalent configuration mechanism.

This approach creates a consistent workflow:

1. CI builds an image from a single source code revision.
2. CI tests the image, attaches metadata, and pushes the image to a registry.
3. The testing environment deploys the built artifact.
4. After approval, the production environment deploys that exact same artifact.
5. Every release can be traced back to its corresponding revision and digest.

If each environment builds its own image, build results can diverge due to dependencies, build timing, or build settings. When an incident occurs, the operations team struggles to tell whether differences come from source code or from the artifact.

### 1.2. Naming, Tagging, and Pinning Digests

An image name typically takes the form:

**<registry>/<namespace>/<application>:<version>**

For example:

**registry.example.com/platform/orders-api:2.4.1**

Tags help humans recognize versions, but registries may allow a tag to be repointed to different content. Therefore, a tag is not an immutable identifier. Kubernetes can pull images by digest:

**registry.example.com/platform/orders-api@sha256:<digest>**

A digest is computed from the image content and thus identifies the exact artifact. A release manifest can record both a human-readable tag in release records and the digest used in deployment configuration.

Practical rules:

- Use a version tag with a clear convention, such as **2.4.1**, instead of relying solely on **latest**.
- Record the digest after pushing an image and deploy by digest in environments requiring high reproducibility.
- Do not overwrite an already published release tag. If the content changes, publish a new version.
- Pin the version or digest of the base image in the Dockerfile and treat base image upgrades as controlled changes.
- Use the same digest in staging and production to guarantee both environments run the identical artifact.
- For private registries, configure access via imagePullSecrets or a platform-supported workload identity mechanism.

imagePullPolicy should also match how images are identified. With digests or immutable version tags, IfNotPresent is usually appropriate so nodes can reuse already-pulled images. If mutable tags are used, Always tells kubelet to check the registry on startup; however, this is still a poor way to manage versions because the same manifest can run different content at different times.

### 1.3. Building Small, Reproducible, Maintainable Images

A good Dockerfile separates the build step from the runtime environment. Multi-stage builds include only the compiled binary or necessary files in the final image, reducing image size and attack surface.

Illustrative example for a Go service:

~~~dockerfile
FROM golang:1.23-alpine AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -o /out/orders ./cmd/orders

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/orders /orders

USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/orders"]
~~~

The base image names in this example illustrate separating the build stage and runtime stage. In an actual pipeline, pin base images to an approved digest and update digests deliberately. For applications requiring certificates, timezones, a shell, or system libraries, choose a runtime image that meets those actual needs; the smallest image is not always the right choice.

Principles to apply:

- Install only required runtime dependencies; exclude compilers, package caches, or debugging tools from production images unless needed.
- Lock dependencies with a lockfile and use reproducible install commands, such as npm ci rather than installing floating versions.
- Do not bake passwords, tokens, private keys, or environment config files into images or build arguments that may be stored in layers.
- Run the application as a non-root user whenever possible; set file permissions appropriately for that user.
- Use JSON/exec form for ENTRYPOINT or CMD so the application process receives OS signals directly.
- Attach OCI labels such as source, revision, and version to support traceability. Pipelines can add SBOMs, vulnerability scan results, and image signatures per organizational release policy.

Example metadata attached using OCI labels:

~~~dockerfile
LABEL org.opencontainers.image.source="https://example.com/platform/orders-api"
LABEL org.opencontainers.image.version="2.4.1"
LABEL org.opencontainers.image.revision="0123456789abcdef"
~~~

These values must come from the pipeline and the actual revision. Do not hardcode a fixed revision in the Dockerfile and forget to update it on release.

### 1.4. Separating Configuration from the Image

A single image can be deployed across multiple environments if configuration is injected at runtime. For example:

- ConfigMaps hold non-secret configuration such as log levels, region names, or internal endpoint addresses.
- Secrets hold required passwords, tokens, and certificates.
- Resource requests/limits and replica counts are managed in manifests or deployment configuration layers.
- Do not build a separate image just to change the URL of a dependent service.

Configuration should be version-controlled with appropriate access permissions. When a Secret changes, verify whether the application reloads configuration automatically or requires rolling out new Pods.

## 2. Stop Signals and Graceful Shutdown

### 2.1. Why Containers Must Handle Stop Signals

Kubernetes routinely terminates Pods during activities such as new version rollouts, scale-downs, node replacements, or workload deletions. Container termination is a normal part of the system lifecycle.

If a process stops immediately, the application may:

- Drop connections while processing requests.
- Abandon tasks or messages that were received but not yet persisted.
- Fail to flush buffered logs, metrics, or data.
- Leave transactions or intermediate states unreleased.
- Return errors to clients during a rollout.

Graceful shutdown gives the application a chance to stop accepting new work, finish in-flight work within a time limit, close connections, and exit cleanly.

### 2.2. Pod Termination Sequence

When Kubernetes receives a request to delete a Pod, the Pod transitions to the terminating state. The endpoint controller updates endpoint status so the Service stops selecting that Pod for new traffic; propagating this update has latency depending on networking components and observation timing.

If the container defines a lifecycle hook, kubelet runs preStop before sending the stop signal. After the hook finishes, kubelet sends the termination signal, typically SIGTERM, to the container process. The application must handle this signal and exit before terminationGracePeriodSeconds expires. If the deadline is exceeded, remaining processes may be terminated with SIGKILL.

The sequence can be visualized as follows:

~~~mermaid
sequenceDiagram
    participant API as Kubernetes API
    participant K as Kubelet
    participant EP as Endpoint controller
    participant APP as Application in container

    API->>K: Request Pod termination
    API->>EP: Pod enters terminating state
    EP->>EP: Update endpoints to stop receiving new traffic
    K->>APP: Run preStop if configured
    K->>APP: Send SIGTERM
    APP->>APP: Stop accepting new requests
    APP->>APP: Complete in-flight requests and tasks
    APP->>APP: Flush data, close connections
    APP-->>K: Process exits
    Note over K,APP: If grace period expires, kubelet may send SIGKILL
~~~

Endpoint updates and hook execution can occur nearly simultaneously across different components. The application must therefore transition itself to a draining state and reject new work; do not assume every proxy or client stops sending traffic the instant SIGTERM arrives.

### 2.3. Ensuring the Process Receives SIGTERM

The main process in a container is typically managed as PID 1. If a Dockerfile uses shell form or a wrapper shell that does not forward signals, the application process may not receive SIGTERM properly.

Exec form passes the application process directly as the entrypoint:

~~~dockerfile
ENTRYPOINT ["/orders"]
~~~

If a shell is needed to prepare the environment, the startup script should replace itself with the application using exec:

~~~sh
#!/bin/sh
set -eu

# Perform required preparation steps here.
exec /orders
~~~

The application must also register a SIGTERM handler. Upon receiving the signal, the handler should switch internal state to draining, stop accepting new requests, wait for in-flight requests within a bounded timeout, and then close resources. Simply increasing terminationGracePeriodSeconds without handling the signal in the application does not produce graceful shutdown.

### 2.4. Choosing the Termination Grace Period and Using preStop Properly

terminationGracePeriodSeconds is the maximum time allotted for Pod termination. The default value is usually 30 seconds; workloads with long requests, background tasks, or data-flushing routines may require a different duration.

When choosing this value, account for:

- Maximum time for an in-flight request to finish.
- Time needed for a queue or message consumer to stop taking new work.
- Time to close connection pools and flush data.
- Propagation delay of endpoint updates across networking components.
- A safety margin for the application to exit before the grace period expires.

preStop is useful when an application needs an action prior to SIGTERM, such as calling an internal endpoint to enable draining mode. This hook does not replace a signal handler. Hook execution time also counts toward the grace period, so a hook that waits too long reduces the time remaining for the application to finish its work.

Example of an application exposing `/internal/drain` to flip readiness to false:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: app
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: http
            scheme: HTTP
~~~

The `/internal/drain` endpoint must be implemented by the application itself. When invoked, the application marks itself as draining so the readiness probe fails, rejects new requests appropriately, and gives in-flight requests time to finish. Kubelet then sends SIGTERM so the application performs its final resource cleanup.

Do not add preStop just to make a manifest look complete. A fixed sleep may help in some systems to allow endpoint changes to propagate, but it consumes grace period time and does not guarantee all network layers have updated. If running a shell command in a hook, make sure the image contains a shell; distroless images typically have no shell. An HTTP hook or a small binary included in the image may be more suitable.

## 3. Container Health Checks

Kubernetes needs to know whether a container has finished starting, whether it should receive requests, and whether it needs to be restarted. Because these three states are distinct, Kubernetes provides three separate probe types.

### 3.1. Startup Probe: Has the Application Finished Starting?

A startup probe determines whether application initialization has completed. It is useful for applications that take a long time to load data, build caches, initialize runtimes, or run internal migrations.

When a startup probe is configured, Kubernetes does not run readiness or liveness probes on the container until the startup probe succeeds. If the startup probe fails consecutively up to its configured threshold, the container is restarted.

A startup probe prevents the liveness probe from mistakenly concluding that a slow-starting application is deadlocked.

Example:

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 30
~~~

With `periodSeconds: 5` and `failureThreshold: 30`, the application has roughly 150 seconds of check time before being considered failed to start. Choose thresholds based on measured startup duration and operational limits, rather than picking arbitrarily large numbers to hide startup errors.

### 3.2. Readiness Probe: Is the Application Ready to Receive Traffic?

A readiness probe indicates whether a Pod can serve requests at the current moment. When the probe fails, the Pod is marked NotReady and its endpoint is removed from normal Service traffic selection. The container keeps running; Kubernetes does not restart a container merely because its readiness probe fails.

Readiness should reflect actual serving capability. An HTTP service might check:

- The server has opened its listener and finished initialization.
- The application is not in draining state.
- Required components for serving requests are functioning.
- Necessary internal resources are ready.

Do not blindly include every external dependency in readiness. For instance, if a service can continue serving cached read requests while an auxiliary reporting system is temporarily down, readiness does not necessarily need to fail just because that reporting system is unreachable. Check only the dependencies that truly determine whether requests can be served.

Example:

~~~yaml
readinessProbe:
  httpGet:
    path: /health/ready
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1
~~~

The readiness endpoint should return success when the application can accept new work. When shutdown starts, this endpoint should transition to failure so the Pod stops receiving new traffic.

### 3.3. Liveness Probe: Is the Application Still Functioning Properly?

A liveness probe detects containers whose process still exists but where the application is no longer making progress—for example, a deadlocked event loop or a server unable to handle requests. When liveness fails consecutively up to the threshold, kubelet restarts the container.

Liveness should not check remote dependencies that can fail transiently, such as a shared database or third-party API. If the database experiences an outage, all Pods could simultaneously fail liveness and restart, amplifying load while the dependent system is recovering. Liveness should focus on the health of the process itself and internal conditions required to keep running.

Example:

~~~yaml
livenessProbe:
  httpGet:
    path: /health/live
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

The liveness endpoint should be lightweight and fast, without performing deep queries across multiple services. If the server can still process health requests and its event loop is responsive, the endpoint can return success even if an auxiliary dependency is temporarily unavailable.

### 3.4. Comparing the Three Probe Types

| Probe | Question Answered | On Failure |
|---|---|---|
| Startup | Has the application finished starting up? | Container is restarted when failure threshold is exceeded |
| Readiness | Can the Pod accept new traffic right now? | Pod is marked NotReady and removed from Service endpoints |
| Liveness | Is the process healthy enough to keep running? | Container is restarted when failure threshold is exceeded |

Do not reuse the exact same endpoint for all three probes just for configuration convenience. A single endpoint rarely expresses three distinct questions accurately. For example, losing database connectivity may justify failing readiness, but it is not necessarily a reason for liveness to restart the process.

### 3.5. Check Types Supported by Kubernetes

- **HTTP GET:** kubelet calls an HTTP path on the container. Suitable for web applications with dedicated health endpoints. HTTP responses from 200 to 399 are treated as success.
- **TCP socket:** kubelet attempts to open a TCP connection to the declared port. This confirms the port accepts connections, though it does not confirm higher-layer protocol handling.
- **Exec:** kubelet runs a command inside the container. Exit code 0 is treated as success. Consider process-spawning overhead and ensure the command exists in the image.
- **gRPC:** uses the gRPC health checking protocol when supported by the application and Kubernetes version. Requires configuring the corresponding health service in the application.

`periodSeconds` specifies the interval between checks; `timeoutSeconds` limits how long a single check waits; `failureThreshold` defines consecutive failures before taking action; `successThreshold` defines consecutive successes to recover status. For startup and liveness probes, `successThreshold` must be 1. Probes also support `initialDelaySeconds`, though a startup probe is usually a clearer way to model slow-starting applications.

## 4. Reference Deployment Manifest

The following example combines an image pinned by digest, non-root execution, all three probes, and controlled termination. The digest in the example only illustrates syntax; when deploying, replace it with the actual digest of an image released by CI.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: app
          image: registry.example.com/platform/orders-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          envFrom:
            - configMapRef:
                name: orders-api-config
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: tmp
              mountPath: /tmp
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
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
                path: /internal/drain
                port: http
                scheme: HTTP
      volumes:
        - name: tmp
          emptyDir: {}
~~~

This manifest assumes the application listens on port 8080 and implements all four declared endpoints: `/health/startup` reports success once initialization finishes; `/health/ready` reflects ability to accept new requests; `/health/live` reflects process health; and `/internal/drain` switches the application into draining mode to stop accepting new work. If the application does not write to `/tmp`, that volume mount can be omitted. If the runtime needs other writable directories, declare appropriate volumes and permissions before enabling a read-only root filesystem.

`maxUnavailable: 0` keeps available Pod capacity intact during a rollout, provided the cluster has enough resources to start new Pods before replacing old ones. Without sufficient capacity, the rollout may stall. Rollout strategy must be chosen alongside capacity, readiness, and application startup time.

## 5. Common Configuration Errors

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| ImagePullBackOff or ErrImagePull | Wrong image name, nonexistent digest, registry requires auth, or node cannot reach registry | Inspect image in Pod spec, Pod events, and image pull credentials |
| CrashLoopBackOff | App exits on startup, misconfiguration, missing dependency, or repeated probe failure | Read current and previous container logs; check events and startup/liveness thresholds |
| Pod running but 0/1 Ready | Readiness endpoint returns error, wrong path/port, or required dependency not ready | Query endpoint from inside Pod; cross-check probe settings and app logs |
| Pod restarts when database temporarily fails | Liveness checks database or shared dependency | Separate readiness conditions from liveness; restart only when the process itself is unhealthy |
| Request errors during rollout | App does not handle SIGTERM, readiness stays true, drain window too short, or slow endpoint propagation | Watch EndpointSlices, shutdown logs, and in-flight request durations |
| Pod takes too long to terminate | preStop hangs, app does not exit, or grace period is overly long | Check hook, signal handler, and actual time required to drain |
| Image works in staging but behaves differently in production | Environments use mutable tags or separate build artifacts | Compare digests, revisions, and runtime configs between the two environments |

Useful diagnostic commands:

~~~bash
# View Pod status and detailed events
kubectl describe pod <pod-name>

# View current container logs
kubectl logs <pod-name> -c app

# View logs from the previous run after a container restart
kubectl logs <pod-name> -c app --previous

# Watch Deployment rollout status
kubectl rollout status deployment/orders-api

# Watch Pods during rollout
kubectl get pods -l app=orders-api -w

# Watch endpoints used by the Service
kubectl get endpointslices -l kubernetes.io/service-name=orders-api -w

# View latest events in the namespace
kubectl get events --sort-by=.lastTimestamp
~~~

When a probe fails, determine which probe failed and what action Kubernetes takes. Readiness failure removes the Pod from Service traffic; liveness or startup failures reaching the threshold can trigger container restarts. Distinguishing these cases helps avoid arbitrarily inflating probe thresholds and masking real bugs.

## 6. Verifying Before Promoting a Workload to the Next Environment

A verification workflow should cover the artifact, serving state, and termination behavior:

1. **Verify the artifact:** match tag, digest, revision, and image source against CI output. Confirm the image can be pulled from the registry using the cluster's identity.
2. **Verify runtime configuration:** confirm ConfigMaps/Secrets exist, the container user has read permissions, and the app does not rely on files present only on developer machines.
3. **Verify startup:** deploy a new Pod and monitor the startup probe. Measure actual startup time to choose appropriate thresholds.
4. **Verify readiness:** confirm the Pod becomes Ready only when able to serve requests. Temporarily make a required dependency unavailable in a test environment to verify expected readiness behavior.
5. **Verify liveness:** simulate a controlled internal hang if permitted by the environment, and confirm kubelet restarts the container only after liveness failures hit the threshold.
6. **Verify shutdown:** send a Pod deletion request while generating test traffic. Confirm the Pod stops taking new requests, in-flight requests have enough time to complete, resources close cleanly, and SIGKILL is not triggered under normal conditions.
7. **Verify rollout:** observe Ready Pod counts, EndpointSlices, and client error rates during a version change. Confirm rollback can redeploy the previous version's digest.

Do not test graceful shutdown solely by running the container locally and pressing Ctrl+C. Behavior must be verified in an environment with kubelet, Services, and endpoint update mechanics similar to the real deployment environment.

## Deployment Checklist

- [ ] Image has a clear registry and namespace; tag reflects the release version.
- [ ] Production manifests reference a verified digest.
- [ ] Environments share the same artifact; configuration is injected at runtime.
- [ ] Image contains no secrets; process runs as an appropriate user with minimal permissions.
- [ ] Entrypoint forwards SIGTERM to the application process.
- [ ] Application stops accepting new work, finishes in-flight work, and closes resources on shutdown.
- [ ] terminationGracePeriodSeconds is sufficient for the measured drain duration.
- [ ] Startup, readiness, and liveness probes answer three distinct questions.
- [ ] Liveness does not depend on external services prone to transient errors.
- [ ] Readiness endpoint reports unready when the application is draining.
- [ ] Rollout and Pod deletion have been tested under synthetic/test traffic.
- [ ] Operations team knows how to inspect Pod events, previous logs, and EndpointSlices during incidents.

When these conventions are applied consistently, every release can be traced to a specific artifact, Pods join and leave Services according to real health state, and Kubernetes receives accurate signals to start, route traffic to, or recover containers at the right time.
