# Pods, Containers, and the Lifecycle of an Application Replica

## Lesson Objectives

In Kubernetes, an application replica is not just a Java process being started. The process runs inside a container, the container resides in a Pod, and the Pod is created, monitored, and replaced by controllers such as a Deployment. Understanding these layers helps you read deployment states accurately, design appropriate probes, and explain why a Spring Boot application can be "running" yet not ready to receive traffic.

This lesson belongs to the **Kubernetes Foundations** chapter of the **SPRING_CLOUD_KUBERNETES** module. The module teaches how to integrate Spring applications with Kubernetes via `DiscoveryClient`, `ConfigMap`, `Secret`, Spring Cloud LoadBalancer, and Configuration Watcher; while also practicing RBAC, configuration updates, Pod health monitoring, and selecting only the Spring Cloud Kubernetes features truly needed for deployment.

After this lesson, you will be able to:

- Distinguish between a container, a Pod, a replica, and a Deployment.
- Describe the lifecycle of a Pod from scheduling to termination.
- Understand the differences between process state, container state, Pod state, and the `Ready` condition.
- Design startup, readiness, and liveness probes for a Spring Boot application.
- Explain why a replica is newly created, removed from a Service, or restarted.
- Build a foundation for using `ConfigMap`, `Secret`, discovery, and load balancing properly.

## 1. From a Process to a Replica

When running a Spring Boot application on a personal machine, we usually picture a Java process listening on port 8080. In Kubernetes, that same application has multiple layers:

    Java process
        → container
        → Pod
        → Deployment replica
        → Service and calling clients

Each layer has a different responsibility:

| Concept | Meaning | Question to answer |
| --- | --- | --- |
| Process | The executing process inside the container | Is the JVM alive and listening on the port? |
| Container | The unit running an image with its own filesystem, environment, and resources | What command starts the container and with what exit code does it stop? |
| Pod | The smallest unit Kubernetes schedules, containing one or more containers sharing networking and lifecycle | Which containers need to share a network address or volume? |
| Replica | A desired Pod copy of a workload | How many Pods does the system need serving concurrently? |
| Deployment | Controller managing ReplicaSets and the rollout process | When the image changes or a Pod fails, how should replacements be created? |
| Service | A stable access point to Pods matching a selector | Which Pods should receive traffic? |

Saying "the application has three replicas" usually means the Deployment maintains three equivalent Pods. It does not mean one Pod contains three containers, nor does it mean one container runs three Java processes.

## 2. What Does a Container Do?

A container is created from an image and runs a command or entrypoint. The image contains the application artifact, the Java runtime, or required base layers. When the container starts, the Kubernetes runtime sets up the execution environment according to the Pod spec:

- filesystem from the image and mounted volumes;
- environment variables;
- ports and the Pod's network namespace;
- resource requests or limits;
- ServiceAccount identity if configured;
- command and arguments;
- declared hooks or probes.

A container is not a full virtual machine. It shares the node's kernel through the container runtime and is constrained by namespaces, cgroups, and security policies. Therefore, a container should not assume it has node administration privileges, access to another container's filesystem, or a fixed IP address.

### 2.1. The Main Process Determines Container State

A container is usually considered running while its main process is alive. If the main process exits, the container terminates. An application can return code `0` on normal exit or a non-zero code on error; Kubernetes and the restart policy use that information along with other conditions to decide the next step.

For a Spring Boot application, the main process is typically the JVM. If the JVM finishes starting up but worker threads become deadlocked or blocked, the container may still be seen as running. This is why the `Running` state is not enough to conclude that the application can serve requests.

Illustrative command:

    java -jar order-service.jar

If environment variables or arguments are needed, ensure the image's command and the Pod spec's command compose properly. A small mistake in the entrypoint can cause the container to exit before Spring Boot even reads its configuration.

### 2.2. Do Not Store Persistent Data in the Container Filesystem

Data written to a container's writable layer is tied to the container's lifecycle. When the container is replaced, that data can be lost. Business data that must persist must go through a database, object storage, persistent volume, or another appropriate system.

Application logs should also be written to standard output and standard error so the platform can collect them. Do not write logs only to a file inside the container and assume that file will survive a rollout.

## 3. What Is a Pod?

A Pod is the unit Kubernetes schedules and whose lifecycle it manages. A Pod can contain a single application container or multiple tightly coupled containers. Containers in the same Pod:

- share a network namespace and typically share the same Pod IP address;
- can communicate over `localhost`;
- can share volumes if volumes are declared;
- are scheduled on the same node;
- are affected together when the Pod is replaced.

A typical Spring Boot application can start with one container per Pod. A sidecar should only be added when there is a clear requirement, such as a proxy or agent that needs the same lifecycle and network namespace.

### 3.1. A Pod Is Not a Small VM

A Pod does not provide an independent machine with a durable IP. A Pod can be deleted and recreated with a different name, UID, and IP. A Service or discovery mechanism is the layer that creates a more stable access point for clients.

A Pod should also not be treated as something to edit manually in place. A Pod managed by a controller will be recreated by that controller from its template. Ad-hoc changes inside a Pod are not traceable deployment changes.

### 3.2. Containers Within the Same Pod

If a Pod has a sidecar, Pod status also depends on how the containers start and terminate. You need to know:

- which container is the main application;
- which container provides proxying, logging, or an agent;
- which containers require shared volumes;
- which container a probe applies to;
- when the sidecar fails, whether the application is still allowed to receive traffic.

Do not add a sidecar just to "be proper Kubernetes." Each additional container increases resource usage, logs, permissions, and failure paths to monitor.

## 4. Replicas and Controllers

### 4.1. Desired State and Observed State

Kubernetes operates on a desired-state model. A manifest describes the desired state—for example, a Deployment needing three replicas. Controllers continuously observe the current state and work to drive it toward the desired state.

    desired replicas = 3
        ↓
    controller creates or keeps ReplicaSet
        ↓
    ReplicaSet creates Pods
        ↓
    scheduler selects nodes
        ↓
    kubelet creates containers
        ↓
    Pods pass readiness conditions

If a Pod fails due to a node issue or is deleted, the ReplicaSet can create a replacement Pod. The new replica does not inherit the temporary filesystem, IP, or process of the old Pod.

### 4.2. Deployment Does Not Directly Run Processes

A Deployment manages ReplicaSets. A ReplicaSet manages the number of Pods. The kubelet on the node and the container runtime are what actually create containers. Therefore, when investigating failures, look at the right layer:

| Symptom | Layer to inspect |
| --- | --- |
| No new Pod created | Deployment, ReplicaSet, quota, scheduler |
| Pod `Pending` | node resources, affinity, taints, volumes, or scheduling |
| Container not running | image, command, secret, volume, runtime |
| Pod `Running` but `NotReady` | readiness probe, dependencies, or application configuration |
| Container restarting repeatedly | process exit, liveness, OOM, or startup failure |
| Service has no backends | selector, Pod labels, and `Ready` condition |

### 4.3. Replicas Are Not Shared-Memory Copies

Three replicas of the same Deployment are three independent processes. Each process has its own heap, its own cache, and may receive requests at different times. If the application needs sessions, locks, or shared data, do not store them only in one Pod's memory.

Your design should clarify:

- whether requests are stateless;
- whether caches can be lost when a Pod is replaced;
- where sessions are stored;
- whether write operations are idempotent;
- whether a rollout can leave two versions coexisting for a period of time.

These questions directly affect retries, load balancing, and configuration updates.

## 5. Lifecycle of a Pod

### 5.1. From Manifest to Scheduled Pod

When a Deployment or similar workload is applied, the high-level steps are:

1. The API Server receives the object and stores the desired state.
2. The controller creates or updates a ReplicaSet.
3. The ReplicaSet creates Pod objects.
4. The scheduler selects a node that satisfies constraints.
5. The kubelet on the node receives the Pod assignment.
6. The kubelet pulls images if needed, sets up the network sandbox, and creates containers.
7. The container runtime starts the process.
8. Probes begin according to configuration.
9. The Pod can become `Ready` once required conditions are met.
10. The Service adds the Pod to its backend pool when the Pod is selected and ready.

Not every step completes instantaneously. Large images, insufficient node resources, slow registries, unattached volumes, or slow application startup can all lengthen the lifecycle.

### 5.2. Pod Phase and Container State

Pod phase is a high-level summary, while container state provides finer detail. These concepts are not synonymous:

| Concept | Interpretation |
| --- | --- |
| `Pending` | The Pod is not fully running yet; it may be waiting on scheduling, images, volumes, or resources |
| `Running` | The Pod has been assigned to a node and at least its main container is running |
| `Succeeded` | All containers terminated successfully, typically suitable for Jobs |
| `Failed` | Containers terminated with errors or were marked failed by the system |
| `Unknown` | Full status could not be collected from the node |

Container state is typically understood through:

- `Waiting`: waiting on conditions to run, possibly with a reason;
- `Running`: the process is running;
- `Terminated`: the process has ended, with an exit code, reason, and timestamp.

A Pod in `Running` phase can still have an auxiliary container in `Waiting` or an application that is not `Ready`. When investigating an incident, read conditions, container statuses, events, and probe results together.

### 5.3. Termination and Graceful Shutdown

When a Pod is deleted or replaced, Kubernetes typically sends a signal so the process can terminate in a controlled manner within an allowed window. A Spring Boot application needs to handle shutdown properly to:

- stop accepting new requests;
- complete or cancel in-flight requests according to policy;
- close connection pools;
- flush necessary logs and metrics;
- release external locks or resources.

If the process does not terminate within the grace period, the container may be forcefully killed. The grace period must fit actual shutdown duration, without being stretched indefinitely since that slows rollouts and scaling.

An order-creation request requires special care if a Pod is terminated mid-flight. Client retries can create duplicate records if the API does not use an idempotency key or duplicate-checking mechanism.

## 6. Container Lifecycle and Restarts

### 6.1. Container Restart vs. Creating a New Pod

Kubernetes can restart a container within the same Pod. In that case, the Pod may retain its IP and metadata, while the container's process and temporary filesystem are recreated. In other cases, a controller deletes the old Pod and creates a new Pod with a different IP, name, or UID.

Distinguish the two scenarios:

| Action | What typically changes | What typically stays at the workload level |
| --- | --- | --- |
| Container restart | process, in-container state, heap | Pod object; Pod IP may often remain across the restart |
| Replacement Pod creation | name, UID, IP, and node may change | Deployment template, Service selector |

Applications must not rely on a Pod IP remaining unchanged after a failure. Clients must use a Service or an appropriate discovery mechanism.

### 6.2. Restart Policy and CrashLoopBackOff

If a process repeatedly exits or a liveness probe repeatedly fails, the kubelet can restart the container with an increasing backoff delay. `CrashLoopBackOff` is a signal that the container is stuck in a failure loop and the system is backing off retries; it is not the root cause itself.

Causes to check can include:

- incorrect command or arguments;
- missing environment variables;
- nonexistent `Secret` or `ConfigMap`;
- permission errors reading configuration sources;
- wrong port or profile;
- dependency connection failures at startup;
- JVM running out of memory;
- liveness probe starting too early;
- application exiting because mandatory configuration is invalid.

Do not simply increase delay times to mask a startup error. Identify why the process exits, then decide on fail-fast, bounded retries, or a startup probe.

## 7. Resource Requests and Limits

### 7.1. Why Resources Affect the Lifecycle

The scheduler uses resource requests to decide whether a Pod can be placed on a node. Containers can be constrained by limits. If a Java application exceeds its memory limit, the container can be `OOMKilled`.

Requests and limits should be based on measurement:

- maximum JVM heap;
- native memory;
- thread stacks;
- metaspace;
- buffers and native libraries;
- sidecars if present;
- actual request load;
- startup spikes.

A Pod stuck in `Pending` because requests are too large is a scheduling issue. A container being `OOMKilled` because limits are too low is a runtime resource issue. The two issues require different remedies.

### 7.2. The JVM in a Container

The JVM must recognize container limits and be configured appropriately for the runtime version. You should not allocate the entire memory limit to the Java heap because the process also needs native memory and other regions.

Conceptual example:

    container memory limit
        = heap
        + metaspace
        + thread stacks
        + direct buffers
        + native memory
        + overhead

If the heap is set close to the limit, a spike in threads or buffers can cause an OOM kill even when the heap is not full. Monitor heap usage and RSS to distinguish in-heap memory leaks from off-heap memory growth.

### 7.3. Resources and Replica Count

When increasing replicas, total resource requests also increase. A Deployment with many replicas when nodes lack remaining capacity will leave Pods `Pending`. When scaling down, local caches and in-memory state on removed Pods are lost.

A ready replica requires all of:

- sufficient resource requests to be scheduled;
- limits not overly tight compared to actual usage;
- probes that do not trigger false restarts;
- dependencies able to handle increased connections when scaling out.

## 8. Probes for Spring Boot Applications

### 8.1. Startup Probe

A startup probe suits applications that take longer to start. Until startup succeeds, Kubernetes can delay evaluating liveness and readiness probes according to the configured probe rules. This helps prevent liveness from restarting a JVM merely because it is loading classes, connecting to a database, or warming caches.

A startup probe should not be used to hide an application that cannot start. If the threshold expires and the application is still not ready, inspect logs and the real root cause.

### 8.2. Readiness Probe

Readiness answers: "Should this Pod receive traffic right now?" When readiness fails, the Pod may remain `Running` but be removed from the Service's eligible backends.

Readiness can check:

- whether the process has started;
- whether the HTTP port is listening;
- minimal dependencies needed to serve business requests;
- whether the application has received required configuration.

Do not mechanically include every dependency in readiness. If an auxiliary system is temporarily degraded while the main endpoint can still serve safely, failing readiness can remove all replicas and cause a larger outage.

### 8.3. Liveness Probe

Liveness answers: "Does this process need to be restarted?" Liveness fits cases where the process is wedged or cannot recover on its own. It should not simply check every external service.

For example, an application might continue serving requests from cache while the Kubernetes API is temporarily slow. If liveness depends directly on that API, a transient network glitch can cause every Pod to restart at once.

### 8.4. Probe Configuration Example

The following snippet illustrates part of a Pod template:

    ports:
      - name: http
        containerPort: 8080

    startupProbe:
      httpGet:
        path: /actuator/health
        port: http
      failureThreshold: 30
      periodSeconds: 10

    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: http
      periodSeconds: 5

    livenessProbe:
      httpGet:
        path: /actuator/health/liveness
        port: http
      periodSeconds: 10

These endpoints must be exposed by the application and secured appropriately. Delay, timeout, and threshold values must be based on actual startup time, load, and behavior; do not copy them verbatim into production.

## 9. From Pod to Service

A Service does not create processes and does not replace Pods. A Service provides a stable address and selects Pods via a selector. A Pod only receives traffic from a Service when its labels match and the Pod is considered eligible to receive traffic.

High-level flow:

    client
        → Service DNS
        → Service port
        → Ready Pod endpoint
        → container port
        → Spring Boot application

If a Pod is `Running` but readiness fails, the Pod may not appear in the serving endpoint group. This is the desired behavior when the application is not ready.

### 9.1. Labels and Selectors

Example labels on a Pod template:

    metadata:
      labels:
        app: order-service
        version: v1

The Service selector must match the intended labels accurately. A selector that is too broad can include Pods from another workload in the same backend pool; a selector that is too narrow leaves the Service with no endpoints.

During a rollout, Pods of both the old and new versions can coexist at the same time. The `version` label helps observe and distinguish them, while the Service selector must reflect the intended routing strategy.

### 9.2. Readiness During Rollouts

A Deployment can create new Pods before removing all old Pods. Readiness ensures the Service routes traffic to new Pods only after the application is ready. If probes are misconfigured, a rollout can:

- stall because new Pods never become `Ready`;
- send traffic to Pods that have not finished starting up;
- remove too many Pods at once if rollout thresholds are inappropriate.

Rollouts should be observed via desired replicas, updated replicas, available/ready replicas, and Pod statuses.

## 10. Pods, ConfigMaps, and Secrets

A Pod is where the application receives configuration, though the Pod alone does not dictate how configuration is loaded. Common sources include:

| Delivery mechanism | Lifecycle characteristics |
| --- | --- |
| Environment variable | Values are typically captured when the process starts |
| Volume mount | Files may be updated by the volume mechanism; the application must re-read them |
| Spring Cloud Kubernetes API reading | Depends on the client, RBAC, caching, and refresh mechanism |

When a Pod is replaced, all environment variables are rebuilt from the spec and referenced sources at Pod creation time. When a `ConfigMap` changes, do not assume a running process has automatically picked up the new values.

If a required `Secret` or `ConfigMap` does not exist, the application may:

- fail to create the container due to an invalid volume or env reference;
- start and then fail-fast due to missing mandatory properties;
- start with a fallback, if the design allows it;
- continue using previously loaded values under a caching mechanism.

Each behavior must be chosen explicitly. Fallbacks are inappropriate for passwords, production endpoints, or critical security policies.

## 11. A Pod Is Not Immortal

Kubernetes is built to replace Pods. A Pod can be replaced because:

- the image or Pod template changed;
- a node is drained or lost;
- the Pod exceeded resource limits;
- the liveness probe failed;
- taints, affinity, or scheduling policies changed;
- an operator deleted the Pod to trigger recreation;
- a controller scaled the workload;
- a rollout requires a new version.

Applications should satisfy these principles:

1. Start repeatably given the same valid configuration.
2. Do not depend on a specific Pod IP or Pod name.
3. Shut down safely within a bounded time.
4. Tolerate losing local caches or transient state.
5. Expose health signals so controllers can make decisions.
6. Emit sufficient logs and metrics to diagnose new replicas.

## 12. Diagnostics Across the Lifecycle

### 12.1. Pod Pending

Check:

- whether nodes have enough CPU and memory for the requests;
- whether taints and tolerations align;
- whether node selectors or affinity rules are overly restrictive;
- whether volumes can be attached and mounted;
- whether namespace quotas are exhausted;
- whether image pull secrets or the registry are available.

`Pending` occurs before the Java process runs, so do not look in Spring Boot logs first for its cause.

### 12.2. ImagePullBackOff

Check:

- image name and tag;
- digest if used;
- whether the registry is reachable from the node;
- `imagePullSecrets`;
- registry read permissions;
- whether the image architecture matches the node.

If the image has not been pulled yet, the container is not running and probes are not the cause.

### 12.3. ContainerCreating

Check:

- volume mounts;
- referenced `Secret` or `ConfigMap`;
- network sandbox;
- container runtime permissions or errors;
- Pod events.

### 12.4. CrashLoopBackOff

Check previous container logs, exit code, and termination reason. Priority questions:

- did the process exit immediately;
- are the active profile and required properties correct;
- did the JVM hit OOM;
- does the command invoke the right artifact;
- did liveness start too early;
- did the application fail due to a transient dependency error.

### 12.5. Running but Not Ready

Check:

- whether the readiness endpoint returns an error;
- whether the probe port is correct;
- whether the app has finished starting up;
- whether required dependencies are available;
- whether Pod conditions show a readiness failure;
- whether the Service has the right selector.

`Running` and `NotReady` can be a valid state during startup. What matters is how long it lasts and the reason it does not pass.

### 12.6. Ready but Requests Fail

When a Pod is `Ready` yet requests fail, also check:

- Service `port` and `targetPort`;
- HTTP or HTTPS protocol;
- path and context path;
- client timeouts;
- `NetworkPolicy`;
- exceptions during request handling;
- load balancing or discovery returning stale targets;
- whether the application received the right configuration.

Readiness is not a test of every business capability. It can pass while a specific endpoint still fails.

## 13. Example Lifecycle: order-service

Suppose a Deployment wants to maintain two replicas of `order-service`:

    Deployment
      desired replicas: 2
        ├── Pod order-service-a
        └── Pod order-service-b

When updating the image to a new version:

1. Deployment creates a new ReplicaSet.
2. New Pods are created from the new template.
3. The scheduler assigns the new Pods to suitable nodes.
4. The kubelet pulls the image and starts the containers.
5. The startup probe waits for the application to finish starting.
6. The readiness probe begins checking traffic-serving readiness.
7. New Pods become `Ready` and are added to the Service backends.
8. The controller gradually scales down old replicas according to the rollout strategy.
9. Old Pods receive the termination signal and shut down.
10. The Service continues routing requests to the remaining `Ready` Pods.

If new Pods fail to become `Ready`, the controller can retain old Pods depending on the rollout strategy. If liveness is configured too aggressively, new Pods may restart before completing startup and never reach `Ready`.

If the new version reads a different `ConfigMap` than the old version, during the rollout the two sets of replicas may behave differently. Whether configuration changes are backward-compatible is an application-level design question.

## 14. Practical Design Principles

### 14.1. Design Stateless First

Every Pod should be replaceable without losing business data. Local caches can be used for optimization, but requests must behave correctly when caches are empty or a new Pod starts up.

### 14.2. Set Finite Timeouts

Clients calling services, the Kubernetes API, or watcher endpoints all need timeouts. An indefinitely hanging request can exhaust thread pools and make readiness or liveness unreliable.

### 14.3. Verify Graceful Shutdown

Do not merely declare a timeout. Test what happens when a Pod is terminated:

- how in-flight requests are handled;
- whether new connections are rejected;
- whether connection pools close cleanly;
- whether message consumers commit or nack/requeue messages;
- whether final metrics are flushed.

### 14.4. Log per Pod, Trace per Request

Pods can be replaced, so logs need a request ID, trace ID, or correlation ID. At the same time, include Pod name or version in metadata to know which replica processed a request.

Do not log Secrets, tokens, or full authentication headers.

### 14.5. Restrict Permissions Inside the Pod

`ServiceAccount`, volumes, and container security context should be chosen according to actual need. If the application does not need to call the Kubernetes API, do not grant resource read permissions just because a module supports discovery or config.

## 15. Replica Verification Checklist

### Container

- [ ] Image uses the right version or digest.
- [ ] Command and arguments start the right artifact.
- [ ] Container port matches the application.
- [ ] Environment and volumes provide all mandatory data.
- [ ] Resource requests and limits are appropriate.
- [ ] Process exits with a diagnosable reason.

### Pod

- [ ] Pod is scheduled onto an appropriate node.
- [ ] Container states and Pod conditions are read together.
- [ ] Pod does not depend on a fixed IP or name.
- [ ] `ServiceAccount` matches requirements.
- [ ] Volumes do not store long-lived data without persistent storage.

### Replica and Service

- [ ] Deployment maintains the desired number of replicas.
- [ ] Labels and selectors match.
- [ ] Readiness accurately reflects traffic-serving capability.
- [ ] Service only includes eligible backend Pods.
- [ ] Rollouts can be paused, observed, and rolled back.

### Spring Boot

- [ ] Startup probe provides enough room for real startup time.
- [ ] Readiness and liveness have distinct purposes.
- [ ] Actuator endpoints are secured and do not leak data.
- [ ] Graceful shutdown has been verified.
- [ ] Logs contain sufficient diagnostic context without exposing Secrets.

## 16. Common Misconceptions

**"A Running Pod means the application is already serving."** `Running` only states that the Pod and container are currently running as observed. Readiness is what directly governs traffic routing.

**"Restarting a container and creating a new Pod are the same."** A restart replaces the process within the same Pod; a new Pod may have a different IP, UID, node, and ephemeral data.

**"A Pod IP is an address for other services to store."** Pod IPs are short-lived. Clients should use a Service or discovery.

**"One replica is a process that can hold session state for all requests."** Replicas are independent. Sessions or shared state must be stored in an appropriate external system.

**"Liveness must check every dependency."** A failing liveness probe triggers a restart. Transient external dependency failures are not always fixed by restarting.

**"Increasing probe delays fixes CrashLoopBackOff."** Delays only help when an application is slow to start. If the command, image, properties, or permissions are wrong, you must fix the root cause.

**"When a ConfigMap changes, every container immediately uses the new values."** Behavior depends on how configuration is delivered to the Pod and the reload mechanism. Environment variables usually require a new Pod; beans must also support refresh.

## 17. Self-Check Questions

**Question 1: How do a Pod and a container differ?**

A container is the runtime environment executing a process from an image. A Pod is the unit Kubernetes schedules, containing one or more containers with shared networking and coupled lifecycle. A Pod is not just another name for a container.

**Question 2: Why might a Pod be Running while a Service sends no requests to it?**

The Pod may not be `Ready` because the readiness probe is failing, labels do not match the selector, the Service port is wrong, or endpoints have not been updated yet. `Running` alone does not prove the Pod is a valid backend.

**Question 3: When the Java process exits, does Kubernetes always create a new Pod?**

Not necessarily. The kubelet may restart the container inside the same Pod according to the restart policy. Only when a controller replaces the Pod does the new Pod get a new UID and address.

**Question 4: Why is a startup probe useful for Spring Boot?**

Spring Boot may need time to load classes, load configuration, connect to dependencies, or warm caches. A startup probe separates the startup phase from a process that is already running but stuck.

**Question 5: When should readiness fail?**

When the replica cannot yet handle requests properly according to defined serving criteria. Readiness should not fail mechanically for every external dependency if doing so would unnecessarily pull the entire workload out of rotation.

**Question 6: Why should applications be stateless when running multiple replicas?**

Because any Pod can be replaced. If critical state lives only in one Pod's memory, subsequent requests routed to another replica may lose data or behave inconsistently.

## Conclusion

A Pod is Kubernetes's scheduling and lifecycle unit; a container is where the Spring Boot process executes; Deployments and ReplicaSets maintain the replica count; Services create a stable access point to matching Pods. A replica is truly useful only when the container starts cleanly, the Pod has appropriate resources, readiness reflects actual serving capability, and the application tolerates Pod replacement.

When preparing for `DiscoveryClient`, `ConfigMap`, `Secret`, Spring Cloud LoadBalancer, or Configuration Watcher, start from this lifecycle. Applications must start repeatably, avoid depending on Pod IPs, handle shutdown, expose observable probes, and clearly distinguish process errors, network errors, permission errors, and configuration errors. That is the foundation for making Spring Cloud Kubernetes features behave predictably in a real cluster.
