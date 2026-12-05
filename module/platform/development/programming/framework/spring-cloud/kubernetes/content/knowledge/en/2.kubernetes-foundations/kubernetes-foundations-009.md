# Readiness, Liveness, and Startup Probes

## 1. Why Probes Matter for Spring Applications

Kubernetes needs to know whether a running container is actually ready to accept traffic and whether it needs to be restarted. A Java process may still exist yet be starting up, hung, disconnected from a mandatory resource, or still finishing configuration loading. Simply checking whether the container is running is not enough to govern call routing and workload lifecycle.

Kubernetes provides three commonly used probe types:

- **Readiness probe** answers: Should the Pod receive new requests right now?
- **Liveness probe** answers: Is the container in a state where it needs to be restarted?
- **Startup probe** answers: Has the application finished its initial startup?

The three probes have different goals. Failing readiness typically removes the Pod from ready endpoints without restarting the container. Failing liveness can cause the kubelet to restart the container. A startup probe protects slow-starting applications by delaying liveness and readiness checks until startup succeeds.

For Spring Cloud Kubernetes, probes also tie into `Service`, `EndpointSlice`, rollouts, Configuration Watcher, and how the application reacts when a `ConfigMap` or `Secret` changes. Properly configured probes help the cluster stop sending requests to an unready Pod while avoiding mass restarts simply because the application needs time to boot.

## 2. Running State vs. Ready State

Three ideas must be distinguished:

1. The container has a running process.
2. The Pod is considered `Ready` by Kubernetes.
3. A `Service` can use the Pod as a ready endpoint.

A Spring process may have already started the JVM without finishing bean initialization. In that case, the container can report `Running`, while the readiness probe still fails. The Service should not place a non-`Ready` Pod into the pool serving normal traffic.

Conversely, a Pod can be temporarily unready because a required dependency is not yet available. That does not necessarily mean the process is broken and needs a restart. Readiness is a traffic-routing signal; liveness is a process-lifecycle signal.

~~~text
Container process running
          |
          +--> startup probe passed? -------- no ---> hold off normal checks
          |
          +--> readiness passed? ------------ no ---> pause incoming traffic
          |                                  yes --> eligible for traffic
          |
          +--> liveness failed? ------------- yes --> kubelet handles restart
~~~

The diagram above is conceptual. Final behavior also depends on success thresholds, failure thresholds, check periods, and how the workload is deployed.

## 3. Readiness Probe

### 3.1. Purpose

The readiness probe checks the container's ability to accept requests at the current moment. Once the probe fails the configured number of consecutive times, the Pod is marked unready. Service endpoints can then be updated to stop sending new traffic to that Pod.

Readiness fits situations such as:

- the application is still booting even though the HTTP server port is open;
- the application is loading or validating configuration;
- connections to a mandatory dependency are temporarily unavailable;
- the application needs to drain out of traffic before graceful shutdown;
- a Pod was just updated and needs cache warm-up time.

Readiness failure is not a restart command. If the application is still alive and can self-recover, pausing traffic is usually safer than restarting repeatedly.

### 3.2. Spring Boot Readiness

A Spring Boot application can use Actuator health endpoints, where liveness and readiness groups are configured according to your Spring Boot version and project dependencies. An illustrative configuration:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health
~~~

When using the readiness endpoint, verify that the actual path and port match the management server configuration. If Actuator runs on a separate port, the probe must target that port or the application must expose the endpoint on the port published by the Pod.

Deployment example:

~~~yaml
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: management
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1
~~~

This is an illustrative snippet. The endpoint must exist in the application and the `management` port name must exist in the container's `ports` declaration.

### 3.3. Readiness Should Not Check Every Dependency Mechanically

Dependency status can be wired into readiness, provided the operational impact is clear. If an auxiliary dependency that does not affect all requests fails and readiness checks everything, the entire Pod can be pulled out of traffic even though most APIs can still serve.

Conversely, if a dependency truly is mandatory for every request and readiness ignores it, the Service may keep routing requests to a Pod guaranteed to fail.

Classify dependencies carefully:

| Dependency | Should it affect readiness? | Reason to consider |
| --- | --- | --- |
| Database mandatory for all requests | Likely yes | Pod cannot fulfill its primary contract without connectivity |
| Optional cache | Usually no | Application can fall back to a slower code path |
| An API used only for a secondary feature | Can be isolated | Should not drop all traffic |
| `ConfigMap` mandatory for startup | Can check at startup | Missing config may be a deployment error |
| Another Service with async retry | Depends on design | Avoid dropping all Pods on transient errors |

Readiness should reflect serving capability against the contract the Service advertises, not merely a count of healthy dependencies.

## 4. Liveness Probe

### 4.1. Purpose

The liveness probe checks whether the process is still running in a self-recoverable way. When liveness fails past its threshold, the kubelet can restart the container according to the restart policy.

Liveness fits conditions such as:

- the process is deadlocked;
- an internal event loop or worker is wedged;
- the application stops responding even though the process still exists;
- unrecoverable internal state that cannot heal without a restart.

Liveness should not check every external dependency. If a database has a transient outage and liveness fails, all Pods can restart simultaneously even though restarting will not fix the database. That can cause retry storms, wipe caches, and worsen the incident.

### 4.2. A Simple Liveness Endpoint

~~~yaml
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: management
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

A liveness endpoint should be lightweight, fast, and reflect states where a restart genuinely helps. Do not let this endpoint run deep queries against external systems if the application does not need a restart when one of those systems temporarily drops.

Passing liveness also does not mean the Pod receives traffic. A Pod can have healthy liveness yet fail readiness while warming up or draining traffic during a temporary condition.

## 5. Startup Probe

### 5.1. Purpose

The startup probe is intended for applications that take a long time to start. When a startup probe is configured, the kubelet waits for the startup probe to succeed before running liveness and readiness probes normally.

This resolves a common conflict: liveness must detect deadlocks quickly once the app is running, yet that same threshold is too short for JVM startup, migrations, cache loading, or large configuration loading.

~~~yaml
startupProbe:
  httpGet:
    path: /actuator/health
    port: management
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 60
~~~

With the sample above, the total allowed startup window is roughly the failure threshold times the period, accounting for response times and kubelet behavior. Do not treat this as a precise stopwatch; measure startup under resource and load conditions close to the target environment.

If the startup probe fails beyond its threshold, the container is treated as failing to start and the kubelet can restart it. Thus, a startup probe is not an unlimited pass to ignore an unstartable application.

### 5.2. Shared Endpoint or Dedicated Endpoint?

You can use the general health endpoint for startup or provide an endpoint tailored to startup. The choice depends on application conditions:

- If all startup prerequisites are represented in the health endpoint, reusing it can be simple.
- If the general endpoint checks dependencies not yet required initially, separate the check so startup is not unnecessarily blocked.
- If startup only requires the HTTP server and core beans, do not force it to wait on an optional dependency.

The goal is distinguishing "still starting up" from "started but hung." The startup probe governs the initial phase; liveness catches problems after that phase.

## 6. Three Probe Check Mechanisms

### 6.1. HTTP GET

An HTTP probe sends a request to the container's IP and port. Success codes follow Kubernetes rules; normally success-range responses pass, while HTTP errors or timeouts fail.

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: http
    scheme: HTTP
    httpHeaders:
      - name: X-Probe
        value: kubernetes
  initialDelaySeconds: 5
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Using a named port avoids repeating port numbers across manifests, but the name must exist in the container's port declaration. The path must be a real endpoint and should not require end-user authentication. If the endpoint demands an application token the kubelet cannot supply, the probe will fail even while business APIs work.

Check that:

- the endpoint binds to the address and port the probe accesses;
- HTTP or HTTPS matches the right scheme;
- the management server does not listen on a separate unreferenced port;
- the endpoint responds faster than the timeout;
- reverse proxies or base paths do not alter the URL.

### 6.2. TCP Socket

A TCP probe only checks whether the kubelet can open a TCP connection to the port. It is useful when an application has no HTTP endpoint, though the signal is more limited.

TCP success shows a process is listening on the port. It does not confirm the process handles requests properly, loaded configuration, or reached dependencies. Therefore, TCP may fit very basic liveness, whereas readiness should usually use HTTP or a check that reflects serving capability more clearly.

~~~yaml
livenessProbe:
  tcpSocket:
    port: http
  periodSeconds: 10
  failureThreshold: 3
~~~

### 6.3. Exec

An exec probe runs a command inside the container. If the command exits with status 0, the probe passes; a non-zero exit code or execution error fails.

~~~yaml
readinessProbe:
  exec:
    command:
      - sh
      - -c
      - test -f /tmp/application-ready
  periodSeconds: 5
  failureThreshold: 2
~~~

Exec can be useful when state is represented by a file or internal command check. However, the command depends on the image's shell, binaries, and filesystem. Minimal images may lack `sh`, `curl`, or assumed tools. Exec probes also spawn extra processes and overhead; commands must be brief, deterministic, and side-effect-free.

Never use probes to run migrations, delete data, call state-mutating APIs, or perform non-idempotent work. The kubelet runs probes repeatedly.

### 6.4. gRPC Probe

A gRPC probe can be used when the application exposes gRPC health checking and the cluster supports this probe type. Service name, port, and TLS configuration must match the server. Do not treat an open TCP port as proof that a gRPC health check succeeds.

If an application exposes both HTTP Actuator and gRPC, choose probes according to the signals representing the contract to protect. For gRPC, verify behavior during server startup, dependency failures, and graceful shutdown.

## 7. Probe Tuning Parameters

Common fields:

| Field | Meaning |
| --- | --- |
| `initialDelaySeconds` | Wait before the first probe check where applicable |
| `periodSeconds` | Interval between checks |
| `timeoutSeconds` | Maximum wait time per check |
| `failureThreshold` | Consecutive failures required to transition to failed |
| `successThreshold` | Consecutive successes required to transition back to passing; readiness commonly uses the default |
| `terminationGracePeriodSeconds` | Graceful termination window when kubelet stops a container, depending on config and version |

Do not pick values merely because they "look safe." Overly long timeouts delay detection and can pile up pending checks. Overly short timeouts cause false negatives under JVM load. Overly short periods create unnecessary load; overly long periods keep sending traffic to failing Pods for longer.

You can estimate reaction latency from consecutive thresholds and periods, though actual behavior must be tested. Probes do not replace metrics and tracing; they are orchestration signals, not a complete observability system.

## 8. Designing Health Endpoints for Spring

### 8.1. Endpoints Must Be Lightweight and Side-Effect-Free

Probe endpoints are called periodically across many Pods. Endpoints should:

- respond quickly;
- not write data;
- not spawn jobs;
- not send state-mutating requests;
- use stable, observable logic;
- clearly distinguish liveness from readiness.

If a probe endpoint calls a slow dependency, bound the dependency timeout. A hanging probe can trigger cascading timeouts and misclassify Pod health.

### 8.2. Liveness and Readiness Have Different Content

Liveness should answer whether the process can continue running on its own. Readiness should answer whether the Pod can accept contract traffic. An application can legitimately report liveness `UP` and readiness `DOWN`—for instance, while waiting on a mandatory database connection or loading configuration.

With Spring Boot Actuator, the `liveness` and `readiness` health groups can be enabled and configured per project dependencies. Explicitly verify which indicators belong to each group rather than dumping every indicator into both.

### 8.3. Dedicated Management Port

Some applications expose management endpoints on a separate port. Declare that port on the container:

~~~yaml
ports:
  - name: http
    containerPort: 8080
  - name: management
    containerPort: 8081
~~~

And point probes to the matching port name:

~~~yaml
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: management
~~~

Declaring `containerPort` is descriptive and enables named port references; it does not make the process listen on that port. Spring must actually bind the management server on the corresponding port.

## 9. Readiness in Rollouts and Graceful Shutdown

When a Deployment updates an image, new Pods must pass readiness before receiving full traffic. Old Pods can be removed from endpoints when termination begins. However, endpoint removal and closing existing connections can lag behind one another.

Spring applications should coordinate:

- readiness to stop receiving new requests;
- graceful shutdown to finish in-flight requests within the allowed window;
- an appropriate `terminationGracePeriodSeconds`;
- connection pool and keep-alive timeouts;
- client retries and timeouts.

Do not assume that failing readiness instantly drops all existing connections. Clients can hold long-lived connections; already-sent requests may still be processing. If business requirements demand no lost data, design idempotency, transactions, and dedicated retry policies.

During a rollout, overly strict readiness can leave zero Pods `Available`. Overly lax readiness can route traffic to Pods that are not ready enough. Test startup duration, warm-up duration, and minimum replica counts together.

## 10. Readiness and Services

A Service picks Pods via its selector, while readiness governs the ready endpoint set. Conceptual flow:

~~~text
Pod template with label app=catalog
             |
             v
Service selector picks matching Pods
             |
             v
readiness probe updates Ready condition
             |
             v
EndpointSlice reflects ready endpoints
             |
             v
Service routes traffic to eligible backends
~~~

A successful DNS lookup does not guarantee a `Ready` backend exists. Likewise, a `Running` Pod does not guarantee business requests will succeed. When investigating failures, inspect the Service selector, `EndpointSlice`, readiness status, and HTTP responses together.

Within the internal network, a Spring application only needs to call the Service name if that is the chosen addressing method. There is no need to query the Kubernetes API to ask which Pods sit behind a Service just to send regular HTTP requests.

## 11. Probes and Configuration Watcher

Configuration Watcher can detect `ConfigMap` or `Secret` changes via the Kubernetes API, yet probes still verify the application's actual serving capability.

For example, when a new timeout configuration is applied:

1. The `ConfigMap` changes.
2. The watcher receives the event or the component re-reads data.
3. The application validates and applies the new configuration.
4. Readiness can reflect that the application is ready with the new configuration, if that configuration is a mandatory condition.
5. Liveness should still restart only when the process enters an unrecoverable state.

Do not use liveness to express "new configuration has not arrived yet." If new config has not arrived yet while the application can still serve safely, readiness or metrics are more appropriate. If mandatory configuration is invalid, define a clear policy: keep old config, pause traffic, fail startup, or stop the process so the controller creates a new Pod.

If a watcher relies on the Kubernetes API, its RBAC must permit reading and watching the required resources. API permissions will not fix a wrong readiness endpoint path or a probe pointing to the wrong port.

## 12. Common Configuration Mistakes

### Probe Points to Wrong Path

The application returns `404` or `401` because the path does not exist or the endpoint requires a different authentication mechanism. Verify the real route inside the container and Actuator exposure settings.

### Probe Points to Wrong Port

The application server listens on `8080`, yet the probe calls an unopened management port, or the port name in the probe does not match the container declaration. Check port bindings, port names, and startup logs.

### Liveness Mirrors Readiness Too Closely

Liveness checks the database, cache, and multiple external APIs. One transient dependency error causes continuous container restarts. Separate their goals: dependencies affecting traffic belong in readiness consideration; liveness checks only conditions needing restart.

### Missing Startup Probe for Slow-Starting Applications

Liveness starts too early and kills the application before Spring finishes booting. Use a startup probe or adjust checks after measuring actual startup time.

### Using Initial Delay Instead of a Startup Probe

`initialDelaySeconds` only delays the first check. If startup time varies widely, a fixed delay is easily too short or too long. A startup probe explicitly models the startup phase and protects subsequent probes.

### Exec Relies on Tools Missing from the Image

The command works on a developer workstation but fails in a minimal production image. Use an HTTP endpoint, TCP, or a command guaranteed to exist in the image; do not install extra tools just to cover a design flaw.

### Probe Endpoint Is Too Heavy

The probe runs deep queries, writes large logs, or calls many dependencies. As the cluster scales replicas, probes themselves generate load and degrade health. Keep endpoints lightweight and enforce reasonable timeouts.

## 13. Ordered Diagnostics

When a Pod is not `Ready` or keeps restarting, check layer by layer:

1. Check Pod status and `Ready` conditions.
2. Check events to see whether probes failed, timed out, or the container restarted.
3. Check path, port, scheme, and port name in the manifest.
4. Call the endpoint from an appropriate place inside the cluster if the environment allows.
5. Read application logs to distinguish unbound server ports, endpoint errors, and failing dependencies.
6. Check `Service` and `EndpointSlice` if the symptom appears as receiving no traffic.
7. Check CPU, memory, and GC pause times if probes time out under load.
8. Check rollout and graceful shutdown if errors appear during updates.

Diagnostic guide:

| Symptom | First thing to check |
| --- | --- |
| Pod `Running` but `NotReady` | readiness path, port, status response, and dependencies |
| Container restarting repeatedly | liveness, startup, exit code, and events |
| Startup timeout | actual startup time, startup threshold, and registry/config |
| Service sends no traffic | selector, endpoints, and readiness |
| Errors only during rollouts | graceful shutdown, connection pools, and warm-up time |
| Errors only under load | probe timeouts, CPU throttling, GC, and thread pools |
| Watcher reports new config yet Pod still fails | config validation, readiness, and apply logs |

Do not raise `failureThreshold` indefinitely before knowing the root cause. Large thresholds only slow down reaction; they do not fix a wrong endpoint or an unstartable application.

## 14. Sample Manifest for a Spring Application

The following sample illustrates all three probes with a management port:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/catalog:1.0.0
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 8081
          startupProbe:
            httpGet:
              path: /actuator/health
              port: management
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

This sample is not a universal standard for every application. Adjust paths, ports, thresholds, and dependencies to match actual behavior. Verify that the application actually exposes these three endpoints and that they are not blocked by inappropriate authentication.

## 15. Design Principles

- Readiness governs traffic routing, not restarts.
- Liveness detects states needing restart, not a checklist of every dependency.
- Startup protects slow initialization without hiding startup failures forever.
- Probes must be lightweight, have timeouts, and cause no side effects.
- Endpoints and ports in manifests must match the actual server.
- Choose HTTP, TCP, exec, or gRPC based on the signal you need to check.
- Coordinate probes with `Service`, `EndpointSlice`, graceful shutdown, and observability.
- When configuration changes via `ConfigMap` or `Secret`, define when the application applies it and which conditions probes reflect.
- Never add RBAC permissions just because a probe fails; probes are typically issued by the kubelet to the container, whereas API permissions are a separate integration concern.

## 16. Conclusion

Readiness, liveness, and startup probes are three distinct signals in a Pod's lifecycle. Readiness protects traffic by excluding unready Pods from ready endpoints. Liveness tells the kubelet when a process may need a restart. Startup lets slow-starting applications initialize without liveness acting prematurely.

For Spring applications, Actuator endpoints can provide clear signals, provided configuration aligns ports, paths, dependencies, and rollout policies. When integrating Spring Cloud Kubernetes, maintain clear boundaries between probes, `Service`, the Kubernetes API, RBAC, and Configuration Watcher. A sound probe reflects the exact operational decision the cluster must make; it does not replace logs, metrics, tracing, or application error handling.
