# Distinguishing In-Place Process Replacement from Creating New-Version Workloads

When changes must be introduced to a running application, two approaches are frequently confused. The first acts directly on the existing process: reloading configuration or restarting the process within the existing environment. The second creates a new workload from a new-version image and configuration, verifies its ability to serve traffic, then shifts traffic over and terminates the old workload.

In Kubernetes, the second approach is typically implemented by updating the Deployment's Pod template so the controller creates a new ReplicaSet and new Pods. This forms the basis of rolling updates, canary deployments, and blue-green deployments. The first approach remains useful for applications that support hot reload or when a process needs to be restarted, but it is not equivalent to releasing a new workload.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand how the cluster maintains desired state and manages workload lifecycles. Distinguishing between these two update methods helps select the right mechanism, prevent runtime configuration from drifting from manifests, control downtime, and enable rollback if a new version fails.

## 1. Where Do the Two Update Approaches Differ?

### In-Place Process Replacement

In-place process replacement operates on the already running environment. The application may receive a signal to reload configuration, or the process may be stopped and a new process started inside the same container.

Examples:

- Sending SIGHUP to a server to reload configuration files if the application supports it.
- Calling an administrative endpoint to refresh routing tables or certificates.
- Using a process supervisor to restart a child process inside the same container.
- Restarting a container after its main process exits.

These operations do not necessarily create a new Pod or change the image. If configuration is only reloaded, the PID and most of the process's in-memory state may be preserved. If the process restarts, its RAM state is lost and the program restarts from the existing binary and configuration.

### Creating a New-Version Workload

Creating a new workload means describing a new application version in the desired state—typically including a new image, new configuration, and a new Pod template. The controller creates new Pods according to the template, waits for them to become ready, and replaces old Pods according to the update strategy.

Examples:

- Building a new image from reviewed source code.
- Attaching a version tag or immutable digest.
- Updating the image in the Deployment.
- Kubernetes creates a new ReplicaSet and new Pods.
- The Service shifts traffic to Ready endpoints matching the selector.
- Old Pods are terminated as the rollout progresses.

### Quick Comparison

| Criterion | In-Place Process Replacement | Creating a New-Version Workload |
|---|---|---|
| What changes | Configuration or process inside the running environment | Pod template, image, and declarative configuration |
| Pod UID | Usually preserved if only reloading/restarting process or container | New Pods have new UIDs |
| Image | Usually keeps the current image | Can use a new image version |
| RAM state | Reload may preserve it; process restart loses it | New Pods start with fresh RAM |
| Pod IP | Usually preserved if the Pod is not replaced | New Pods usually get new IPs |
| Ability to verify before receiving traffic | Limited when acting directly on serving replicas | Can check readiness of new Pods before shifting traffic |
| Rollback capability | Depends on application mechanisms and how config is stored | Has controller revisions, images, and manifests for redeployment |
| Reproducibility | Easy to introduce drift between runtime and declaration | Easily reproducible from versioned images and configurations |
| Suitable scenarios | Supported config reloads, refreshing resources without changing binaries | Releasing code, runtime, dependencies, or config requiring rollout |

This does not mean in-place reload is always wrong or a rollout is always necessary. What matters is understanding which operation actually changes what, and what state will be lost.

## 2. Distinguishing Reload, Process Restart, Container Restart, and Pod Replacement

Terms like "restarting the application" are often used loosely, yet Kubernetes manages them at different layers.

| Operation | Process | Container | Pod | What Is Typically Preserved |
|---|---|---|---|---|
| Configuration hot reload | Same process, reloads part of config | Kept | Kept | PID, most of RAM, and volumes |
| Child process restart via supervisor | New process | Container unchanged | Kept | Pod, volumes; old process RAM is lost |
| Main process exits and kubelet restarts container | New process | New container instance | Usually keeps Pod UID | Pod spec, Pod IP, and volumes; container writable layer is recreated |
| Deleting a controller-managed Pod | New process | New container | New Pod | PVCs can reattach; old Pod's RAM, Pod IP, and emptyDir are lost |
| Deployment rollout | New process in new Pod | New container | New Pod | Data in external services and persistent volumes per configuration |

### Hot Reload

Hot reload only works if the application has logic to re-read configuration or safely swap active resources. Some servers can open a new configuration file, validate its contents, build a new runtime configuration, and route subsequent requests to it. If the file is invalid, the application can keep the old configuration and report an error.

Hot reload is commonly suitable for:

- Logging configuration or log levels.
- Routing tables or endpoint lists.
- TLS certificates when the application supports safe reload.
- Feature flags or business rules that can change independently of the binary.

Not every configuration change can be reloaded. Changing listening ports, thread pool structures, internal schemas, or loaded libraries may require a restart.

### Process Restart

A process restart creates a new process from the existing executable and environment. It can recover from certain stuck states or reload configuration read only at startup. RAM, connection pools, local caches, and in-flight requests of the old process are lost.

If processes are managed by a supervisor, the container can keep running while a child process is replaced. If the container's main process exits, the runtime reports that the container has terminated and kubelet applies the Pod's restart policy.

### Container Restart

When a container restarts inside the same Pod, the Pod UID and Pod IP generally remain unchanged, while the container instance and internal processes are recreated. Volumes mounted to the Pod persist; the container's writable layer is recreated. Data in RAM is lost. Data in `emptyDir` persists for the lifetime of the Pod.

### Pod Replacement

When a Pod is deleted and the controller creates a new Pod, the new Pod gets its own UID and IP, new containers, and a fresh ephemeral filesystem. The new Pod is created from the controller's current Pod template. PVCs can be reattached if the storage class, access mode, topology, and volume state allow.

Key takeaway: restarting a container does not automatically update the image or the Pod template configuration. To release a new version in a controlled way, you must update the desired state and let the controller create workloads from that version.

## 3. Why Does Creating New Workloads Fit the Declarative Model?

Kubernetes operates on a declarative model. Operators describe the desired state; controllers continuously compare actual state against desired state and reconcile them toward convergence.

For a Deployment:

- The Deployment holds the desired replica count and Pod template.
- A ReplicaSet represents one version of the Pod template.
- The ReplicaSet creates or deletes Pods to achieve the requested replica count.
- The Service selects Pods matching its selector and forwards traffic to ready endpoints.

When the image or a field in the Pod template changes, the Deployment detects the new template and creates a new ReplicaSet. The controller orchestrates the rollout between the old and new ReplicaSets.

~~~mermaid
flowchart TD
    M["Manifest / GitOps source"] --> D["Deployment: desired Pod template v2"]
    D --> R2["ReplicaSet v2"]
    R2 --> P2A["Pod v2 A"]
    R2 --> P2B["Pod v2 B"]
    D --> R1["ReplicaSet v1"]
    R1 --> P1["Pod v1"]
    P2A --> H["Readiness checks"]
    P2B --> H
    H --> S["Service endpoints"]
    P1 --> S
    D -->|"rollout complete"| X["Scale down ReplicaSet v1"]
~~~

The diagram illustrates the transition period: old and new Pods can coexist. Only Pods satisfying endpoint readiness criteria receive normal traffic; rollout settings govern replacement speed and allowed disruption.

### Declaration Is the Source of Truth

If you edit files inside a container via shell commands, replace a binary manually, or modify configuration directly on a single Pod, actual state can drift from the manifest. A Pod replaced later will be recreated from the old template and manual changes disappear.

With GitOps, a controller can also continuously synchronize the cluster to match the state in a repository. Direct changes outside Git may be overwritten. Therefore, version changes should be recorded in the source of truth, reviewed, and deployed through a pipeline or GitOps controller.

## 4. New-Version Images and Immutability

A rollout is reliable only when you know the exact image being deployed.

### Avoid Relying on Mutable Tags

Tags like `latest`, `stable`, or `prod` can be repointed by the registry to different contents over time. If multiple nodes pull the same tag at different times, they can end up running different images even though the Pod template displays the exact same tag string.

Prefer using:

- A unique version tag per release, such as `orders-api:2.4.1`.
- Even better, pin the image by SHA-256 digest to reference exact artifact contents.
- A build process that generates provenance and signatures if the system requires origin verification.
- A registry policy preventing released tags from being overwritten.

Example:

~~~yaml
containers:
  - name: api
    image: registry.example.com/orders-api:2.4.1
~~~

Or referencing by digest:

~~~yaml
containers:
  - name: api
    image: registry.example.com/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

The example digest above only illustrates format; when deploying, use the actual digest returned by the registry.

### ImagePullPolicy Does Not Update Running Containers

`imagePullPolicy` determines image-pulling behavior when a container is created. It does not cause a running container to change when a tag changes in the registry.

- `IfNotPresent`: uses the image already present on the node if it matches the reference.
- `Always`: on container startup, kubelet queries the registry to resolve the reference; for mutable tags, contents are resolved at pull time.
- `Never`: does not pull from the registry; the image must already exist on the node.

If the Pod template does not change, changing the contents behind a tag in the registry does not automatically trigger a Deployment rollout. For a controlled rollout, update the reference in the Pod template, ideally using a unique tag or digest.

## 5. What Triggers a Deployment Rollout?

A Deployment rollout occurs when the Pod template in `.spec.template` changes. Common changes include:

- Container image.
- Environment variables or ConfigMap/Secret references.
- Command, args, ports, or volume mounts.
- Labels or annotations inside the Pod template.
- Probes, resource requests/limits, or security context.
- ServiceAccount or scheduling constraints.

Changing Deployment metadata outside the Pod template does not necessarily create a new ReplicaSet. If you need to trigger a rollout so Pods read updated configuration, the change must be reflected in the Pod template—for example, adding a checksum of the ConfigMap/Secret to an annotation.

Example Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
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
      annotations:
        config-revision: "2026-12-02-01"
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.4.1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
~~~

The `config-revision` annotation is an example of recording configuration version in the Pod template. In real pipelines, a checksum generated from the configuration contents can be used instead of a manual date string.

## 6. RollingUpdate and Recreate

Deployment supports two primary update strategies.

### RollingUpdate

`RollingUpdate` creates new Pods and scales down old Pods in batches. It is the common strategy for minimizing downtime.

Two key parameters:

- `maxSurge`: the number of Pods above the desired replica count that can exist during the rollout.
- `maxUnavailable`: the number of Pods that can be unavailable during the rollout.

For example, three replicas with `maxSurge: 1` and `maxUnavailable: 0` allows creating at most one extra Pod and requires keeping three Pods ready during the rollout. This requires the cluster to have enough CPU, memory, quota, IPs, and scheduling capacity for the new Pod.

`RollingUpdate` can cause old and new versions to run concurrently. Applications, APIs, message formats, and database schemas must remain compatible during this period.

### Recreate

`Recreate` terminates existing Pods before creating new Pods. This strategy fits when two versions cannot run simultaneously—for instance, an application that allows only a single instance to access an exclusive resource, or two versions incompatible over a shared file format.

In return, the service may experience a period of downtime while new Pods start up and become Ready. `Recreate` does not inherently protect data; the application still needs persistent state storage and a recovery plan.

### Comparison

| Criterion | RollingUpdate | Recreate |
|---|---|---|
| Old and new Pods coexist | Possible | Not per strategy workflow |
| Downtime | Can be greatly reduced with sufficient replicas and proper readiness | Usually has an outage window |
| Capacity demand | Needs capacity for surge Pods | May need less concurrent capacity |
| Version compatibility | Must support coexistence | Does not need coexistence during update, yet still requires data compatibility |
| Suitable use cases | Stateless APIs, services able to run multiple replicas | Single-instance apps or incompatible concurrent execution |

## 7. Readiness Determines When New Pods Receive Traffic

A new Pod should not receive traffic immediately when the container process starts. It may need to load configuration, connect to a database, initialize caches, or check dependencies.

A readiness probe indicates whether a Pod can accept new requests. When readiness fails, the Pod is removed from the Service's ready endpoints set. When the probe succeeds, the endpoint can be added back.

Notes:

- Readiness does not restart the container.
- Liveness is the probe that causes kubelet to restart the container after consecutive failures reach the threshold.
- Startup probe is for slow startup processes; while the startup probe has not succeeded, readiness and liveness probes do not run yet.
- The readiness endpoint should reflect actual serving ability, not merely return a hardcoded HTTP 200.
- Optional dependencies do not necessarily need to make the Pod NotReady if the application can degrade gracefully.

If new Pods fail to become Ready, the Deployment may halt scaling down additional old Pods as expected. This protects the service but can also stall the rollout; check Events, probes, image pull, and capacity.

## 8. Graceful Termination of Old Workloads

When old Pods are replaced, Kubernetes sends a termination signal to containers following the termination lifecycle. The application should catch SIGTERM to:

1. Stop accepting new requests or work.
2. Mark readiness false and drain traffic.
3. Finish in-flight requests within the time limit.
4. Commit data or save checkpoints.
5. Close connection pools, consumers, and resources.
6. Exit before `terminationGracePeriodSeconds` expires.

`preStop` can initiate drain logic before SIGTERM is sent. Hook execution time counts toward the grace period, so total drain and shutdown time must fit within that budget. If the process does not exit in time, the runtime can send SIGKILL.

Do not rely solely on the Service removing the endpoint as sufficient to finish in-flight requests. Keep-alive connections or requests already routed to an old Pod can persist during the transition period. The application must handle draining at the server layer.

For workers, shutting down must stop fetching new messages, finish or release uncommitted work, update checkpoints, and acknowledge in proper order. Consumers need to be idempotent because messages may be redelivered after an old worker stops.

## 9. Configuration and Secrets During Updates

Not every ConfigMap/Secret change automatically creates new Pods.

### Environment Variables

Values are loaded into the environment when the container starts. If a ConfigMap or Secret is modified, the environment of a running process does not automatically update. New Pods must be created, or the application must have another mechanism to fetch new configuration.

### Volume Mounts

Kubernetes can update the contents of projected ConfigMap/Secret volumes after a synchronization interval. The application must re-read the files to pick up new contents. Mounts via `subPath` do not receive automatic updates via this mechanism.

### Controlled Deployment Practices

- Version configuration or compute a checksum from ConfigMap/Secret contents.
- Record the checksum/revision in an annotation on the Pod template to trigger a rollout.
- Update Secrets only through a secret manager or controlled pipeline.
- Verify readiness after new Pods load the configuration.
- Avoid writing plaintext secrets into annotations, labels, or logs.

If the application supports hot reload, a reload mechanism can be used instead of a rollout for certain types of configuration. Confirm that the application successfully loaded the configuration and has a way to revert if the new contents fail.

## 10. Maintaining Compatibility While Old and New Versions Coexist

A rolling update does not switch all replicas at the exact same instant. For a period, clients may hit either old or new Pods. Therefore, shared components need backward and forward compatibility.

### API Compatibility

- Do not immediately remove request/response fields used by old clients during a rollout.
- Add new fields in a way old clients can ignore.
- If semantics change, use versioning or feature flags.
- Check internal clients, jobs, and workers still running the old version.

### Database Schema Compatibility

Use the expand-and-contract workflow:

1. Add new columns/tables without removing old structures yet.
2. Deploy code capable of working with both old and new schemas.
3. Backfill data and verify.
4. Transition all workloads to the new version.
5. Only after confirming no old consumers remain, drop old structures in a separate release.

### Message Compatibility

If a new producer emits a new event format while old consumers are still running, old consumers must ignore unknown fields or schemas must be versioned. Do not change the meaning of existing fields without a transition step.

### Feature Flags

Feature flags separate code deployment from feature activation. You can deploy new code with the feature disabled, observe metrics, and enable it gradually. Flags also need owners and cleanup plans after transition to avoid accumulating stale logic branches.

## 11. Canary and Blue-Green Deployments

`RollingUpdate` is a progressive replica replacement strategy. Canary and blue-green are higher-level traffic orchestration patterns, typically using two workload groups or dedicated routing rules.

### Canary

Canary directs a small percentage of traffic to the new version first. If metrics and error rates meet criteria, traffic percentage increases gradually; otherwise, traffic is routed back to the stable version.

~~~mermaid
flowchart TD
    C["Client traffic"] --> G["Gateway / traffic router"]
    G -->|"90%"| V1["Stable workload v1"]
    G -->|"10%"| V2["Canary workload v2"]
    V1 --> M["Metrics and SLO"]
    V2 --> M
    M --> D{"Healthy?"}
    D -->|"Yes"| P["Increase v2 traffic"]
    D -->|"No"| R["Return traffic to v1"]
~~~

Canary requires a clear way to split traffic, version-differentiated metrics, and stop thresholds. Running one new Pod while a Service selects randomly across all endpoints does not necessarily produce a stable canary percentage.

### Blue-Green

Blue-green maintains two environments/workloads:

- Blue is the version currently serving traffic.
- Green is the new version deployed and verified independently.
- Once Green meets criteria, the router or Service selector switches traffic to Green.
- Blue is kept during an observation period so traffic can be switched back quickly if needed.

Blue-green requires capacity to run both versions concurrently and must handle data compatibility. Switching traffic back to Blue does not undo database changes or side effects created by the Green version.

## 12. Rollback and the Limits of Reverting

A Deployment retains revision history of the Pod template. You can inspect status and history:

~~~bash
kubectl rollout status deployment/orders-api -n shop
kubectl rollout history deployment/orders-api -n shop
kubectl rollout history deployment/orders-api -n shop --revision=3
~~~

Revert to the previous revision:

~~~bash
kubectl rollout undo deployment/orders-api -n shop
~~~

Or redeploy a known image reference:

~~~bash
kubectl set image deployment/orders-api api=registry.example.com/orders-api:2.4.0 -n shop
kubectl rollout status deployment/orders-api -n shop
~~~

In a GitOps environment, rollback changes should be recorded in Git or the source of truth so the controller does not reconcile the faulty version back in. `kubectl rollout undo` modifies the Deployment inside the cluster; if Git still declares the new version, the GitOps controller may revert state back to that version.

Rolling back a Pod template does not automatically:

- Restore altered database data.
- Undo transactions or published messages.
- Revoke replaced secrets or certificates.
- Restore files written to PVCs or object storage.
- Reverse side effects on partner systems.

Therefore, rollback must be paired with compatible migrations, backups, forward-fixes, or data recovery procedures. Do not run destructive schema migrations without a compatibility and recovery plan.

## 13. Monitoring Progress and Diagnosing Rollouts

Common commands:

~~~bash
kubectl get deployment orders-api -n shop
kubectl rollout status deployment/orders-api -n shop
kubectl rollout history deployment/orders-api -n shop
kubectl get replicasets -n shop -l app=orders-api
kubectl get pods -n shop -l app=orders-api -o wide
kubectl describe deployment orders-api -n shop
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
~~~

### New Pods Fail to Start

Check:

- Whether the image reference exists and nodes can pull the image.
- Registry credentials, DNS, and networking.
- Whether Pods are Pending due to insufficient CPU/memory, quotas, taints/tolerations, or affinity rules.
- Whether ConfigMaps, Secrets, volumes, and ServiceAccounts exist.
- Container commands/args and application logs.

### Pods Run but Are Not Ready

Check the readiness endpoint, startup duration, dependencies, cache warmup, and Events. If readiness is too strict, Pods may never receive traffic. If readiness is too lenient, Pods unable to serve properly will receive requests.

### Rollout Is Stalled

Check:

- Whether new Pods have `ImagePullBackOff`, `CrashLoopBackOff`, or `Pending`.
- Whether `maxSurge` exceeds available capacity.
- Whether `maxUnavailable` leaves too few serving replicas.
- Whether probes have misconfigured ports/paths or timeouts.
- Whether admission policies or quotas reject new Pods.
- Whether `progressDeadlineSeconds` has been exceeded.

### Rolled Back Yet Errors Persist

Check database schema, ConfigMaps/Secrets, message formats, external side effects, and written data. `rollout undo` only reverts the Pod template to a previous revision; it does not guarantee all dependencies returned to their prior state.

## 14. New-Version Workload Release Workflow

A practical workflow for Deployments:

1. **Build:** build the image from a reviewed commit; generate a release tag and digest.
2. **Verify:** run tests, scan, and verify provenance/signature per policy.
3. **Prepare:** update manifest/Helm values/Kustomize/GitOps source with the new image digest and configuration.
4. **Review:** inspect Pod template changes, permissions, resource requests/limits, probes, and rollout strategy.
5. **Deploy:** apply changes via pipeline or GitOps.
6. **Observe:** monitor rollout status, readiness, error rates, latency, restarts, saturation, and business metrics.
7. **Promote:** if using canary, increase traffic according to defined thresholds.
8. **Complete:** confirm new replicas are ready, old workloads have terminated, and the revision is recorded.
9. **Rollback or forward-fix:** if criteria fail, revert to a verified version or release a compatible fix.

Do not check only whether the Pod phase is `Running`. `Running` indicates containers are executing; `Ready` reflects that the Pod meets readiness conditions and can be used by the Service as configured.

## 15. Choosing an Update Method by Scenario

| Scenario | Suitable Approach | Reason |
|---|---|---|
| Changing log level when app supports reload | Hot reload | No need to change binary or Pod |
| Updating certificates with a safe reload mechanism | Reload or controlled rollout | Choose based on application capability and audit needs |
| Code bugfix or library update | New image and rollout | Needs a new artifact, readiness verification, and a revision |
| Changing runtime/base image | New image and rollout | Entire execution environment changes |
| Changing environment variable | Create new Pods from updated template | Process environment of running containers does not auto-update |
| Updating a mounted ConfigMap file | File reload or rollout | Depends on whether app re-reads files and mount type |
| Two versions cannot run concurrently | Recreate or dedicated migration plan | Avoids conflicts during coexistence, accepting downtime if needed |
| High-risk release | Canary or blue-green | Limits blast radius and provides clear stop points |
| Need to replace a stuck process without code/config changes | Process/container restart via appropriate mechanism | Narrow impact, though not a new version release |

## 16. Common Misconceptions

**"Restarting a Pod updates to the new image."** Pods are recreated from the current Pod template. If the template still references the old image, the new Pod still runs the old image.

**"Changing a tag in the registry changes the binary in running Pods."** Running containers do not automatically pull or swap images. The Pod template must change to trigger a rollout.

**"`kubectl rollout restart` restarts the process inside the same Pod."** This command triggers a rollout by modifying the Pod template, causing the Deployment to create new Pods.

**"A Running Pod can receive traffic."** `Running` does not replace `Ready`. A Pod may be running yet still initializing or unable to reach dependencies.

**"RollingUpdate never has downtime."** Insufficient capacity, misconfigured readiness, version incompatibility, or dependency errors can still cause outages.

**"Deployment rollback undoes the entire release."** Rollback mainly restores the Pod template. Databases, messages, stored data, and external side effects require separate plans.

**"Editing a file inside a container counts as a release."** Manual changes can be lost when a container or Pod is replaced and are not recorded in the source of truth.

**"Hot reload is always safer than a restart."** Reloading partial configuration can create inconsistent state if the application does not apply changes atomically or validate the new configuration.

## 17. Self-Check

1. How do hot reload, process restart, container restart, and Pod replacement differ in terms of PID, RAM, filesystem, and Pod UID?
2. Why does changing the contents of an image tag in a registry not automatically trigger a Deployment rollout?
3. Which Deployment field changes to create a new ReplicaSet?
4. When should you choose `RollingUpdate` vs. `Recreate`?
5. Why are readiness probes critical when old and new Pods coexist?
6. A new version changes the database schema. What is needed so old and new Pods can operate together during the rollout?
7. Why is `kubectl rollout undo` insufficient to recover a release that modified data?
8. When using GitOps, why must a rollback be recorded in the source of truth instead of only running commands against the cluster?
9. Choose an update approach for a logging change, a code patch, and an environment variable change; explain why.

In-place process replacement suits changes that the application supports reloading or requires restarting within the same environment. Creating new-version workloads suits releasing code, runtimes, and declarative configurations. By combining Deployment rollouts, immutable images, readiness, graceful termination, cross-version compatibility, and rollback plans, the cluster can replace workloads incrementally while keeping service state under control.
