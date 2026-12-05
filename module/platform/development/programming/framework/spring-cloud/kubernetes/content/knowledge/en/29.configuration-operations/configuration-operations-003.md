# Tracking Applied Configuration Versions on Each Pod

In the **Configuration Operations** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson teaches how to determine which configuration each Pod is actually using. The goal is to produce application-level evidence, reconcile it against the desired version, and detect replicas that have not yet updated.

A changed ConfigMap does not prove every Pod has read the new version. A successful refresh call also does not prove every business component has applied the change. With multiple replicas, you must track each process individually and verify the convergence state of the entire Pod set.

After this lesson, you will be able to:

- Distinguish between source version, desired version, and applied version.
- Design a status record containing Pod identity, configuration scope, and runtime evidence.
- Expose status via an internal endpoint without leaking Secrets.
- Verify rollout, refresh, rollback, and missing-observability scenarios on each replica.

## 1. Three Version Layers to Distinguish

| Layer | Question answered | Example |
| --- | --- | --- |
| Desired | Which configuration does this deployment expect the cohort to use? | Pipeline selects `cfg-r2` |
| Observed | What data has the process seen? | Mounted file or config source already contains r2 |
| Applied | Which version is business code or the runtime resource using? | The rule set serving requests is r2 |

An intermediate `Validated` step may also be needed: data has been parsed and validated, but has not yet replaced the active state.

Example with three Pods of the `orders` application:

| Pod | Observed source | Active configuration | Interpretation |
| --- | --- | --- | --- |
| orders-a | cfg-r2 | cfg-r2 | Applied |
| orders-b | cfg-r2 | cfg-r1 | Received but not yet applied, or apply failed |
| orders-c | cfg-r1 | cfg-r1 | Has not received the new source yet |

If an endpoint only reads `Environment.getProperty("config.revision")`, it might report r2 while a bean or connection pool still uses r1 values. Therefore, the Applied record must be bound to the object or resource actually in use.

In this lesson, the illustrative scope is **order-policy**, which defines rules limiting the number of items in an order. This is non-secret configuration, convenient for testing behavior before and after changes.

## 2. Choosing Version Identifiers and Scope

### 2.1. Do Not Misuse Metadata as Evidence

| Value | Useful for | Does not prove |
| --- | --- | --- |
| ConfigMap `resourceVersion` | Tracing changes in the Kubernetes API | Beans have applied the data |
| `metadata.generation` if the resource type uses it | Tracking spec generation per resource mechanics | Application runtime configuration |
| Git commit or release ID | Linking to the release workflow | Actual post-merge/override data in each Pod |
| Checksum annotation on Pod template | Tying content to the Pod template and triggering rollout when template changes | The process has applied the content |
| Deployment revision | Tracing Pod template history | Which ConfigMap version is in use |
| Version ID published by runtime | Reconciling application state | Whole system has converged if only one replica was read |

`resourceVersion` is an opaque value; keep it as reference data, do not compare it as a business sequence number or use it as a system-wide release ID. [Kubernetes API and resource versions](https://kubernetes.io/docs/reference/using-api/api-concepts/#resource-versions).

A Deployment creates a revision when the Pod template changes. Rolling back a Deployment only reverts the Pod template to the previous version; it does not automatically revert the contents of a same-named ConfigMap to old data. [Deployment revisions and rollback](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-back-a-deployment).

### 2.2. One Release ID Bound to One Content Set

Configuration example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders
  namespace: config-lab
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  policy.properties: |
    release-id=cfg-r1
    max-items=20
```

Conventions in this lesson:

- `release-id` is issued by the release process.
- Never reuse the same ID for different content within the same scope.
- Keep the ID and policy data in the same consistently read document.
- Distinguish a new release from an old version re-selected during rollback.

If rolling back to r1 content, the system may re-select ID r1 or create a new release explicitly recording the rollback relationship. Either way, the workflow must compare against the current target; do not conclude an ID that looks "smaller" is wrong.

### 2.3. Fingerprints Must Reflect the Exact Scope

In addition to the release ID, a fingerprint can be computed over normalized effective configuration. For this lesson's policy:

```text
order-policy/v1
maxItems=20
```

The fingerprint excludes the release ID, so two releases with identical behavior can share the same fingerprint. When checking a release target, still compare both ID and fingerprint if the contract requires it.

Clearly normalize key names, ordering, data types, and default values. Do not hash raw YAML and treat whitespace changes as behavioral changes.

With multiple sources, the record must express scope or a set of component versions, such as `order-policy`, `http-client`, `db-credentials`. Do not take one ConfigMap's revision to represent all application configuration.

For Secrets, use a separately issued non-sensitive version ID and appropriate application evidence. Never output password hashes or full Secret contents to compute an observability fingerprint.

## 3. Defining the Per-Pod Status Contract

An illustrative report:

```json
{
  "application": "orders",
  "namespace": "config-lab",
  "podName": "orders-a",
  "podUid": "uid-a",
  "processInstanceId": "process-a",
  "scope": "order-policy",
  "applied": {
    "releaseId": "cfg-r2",
    "effectiveFingerprint": "sha256:...",
    "appliedAt": "2026-11-25T04:00:10Z"
  },
  "observedAt": "2026-11-25T04:00:15Z"
}
```

UID, process ID, and fingerprint values in the JSON merely illustrate structure. In real runs, obtain genuine identifiers and fingerprints from the application.

Key fields:

| Field | Role |
| --- | --- |
| `podUid` | Distinguishes Pods deleted and recreated with the same name |
| `processInstanceId` | Distinguishes a new container run within the same Pod |
| `scope` | Clarifies which part of configuration is being attested |
| `releaseId` | Version installed into the active state |
| `effectiveFingerprint` | Detects same ID with differing effective content |
| `appliedAt` | Timestamp when this process applied the state |
| `observedAt` | Timestamp when the report was generated to aid freshness checks |

A Pod UID can remain unchanged when a container restarts. Therefore, caching reports solely by Pod name or UID can mistakenly retain evidence from a previous process.

Do not let the application derive "desired" from the very value it is using and self-declare a match. Desired must come from the release record or an independent orchestrator; the application supplies Applied evidence.

If required configuration has not yet been applied, report no valid state yet or an explicit error. Never return a default ID like `latest` and allow the observability system to treat it as success.

## 4. Providing Pod Identity via the Downward API

Snippet to merge into an existing Deployment container:

```yaml
env:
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
```

The Downward API supplies these Pod fields to the container without requiring the application to call the Kubernetes API just to identify itself. [Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/).

You can put the desired revision in a Pod template annotation to trace deployment intent. However, an annotation does not automatically become Applied confirmation. With hot refresh, a static annotation may also remain unchanged throughout the Pod's lifetime.

The observer must match `podUid` in the report against live Kubernetes inventory. Connecting to a recycled IP address must never inherit evidence from an old Pod.

## 5. Binding Evidence to Actual Runtime State

The Java section below is an illustrative design for Java 17 and above. Classes are placed in the same `demo.config` package, inside a Spring Boot application with web, Actuator, and Spring Cloud Context integration matching the release.

The application uses an immutable object holding both the policy and evidence. Swapping the policy and publishing Applied occur through a single reference swap.

### 5.1. Component Holding the Active Policy

```java
package demo.config;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.HexFormat;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.stereotype.Component;

@Component
public final class RuntimePolicy {

    public record Candidate(String releaseId, int maxItems) {
    }

    public record Evidence(
            String releaseId,
            String effectiveFingerprint,
            Instant appliedAt) {
    }

    public record Decision(String releaseId, boolean accepted) {
    }

    private record Active(Candidate policy, Evidence evidence) {
    }

    private final AtomicReference<Active> active = new AtomicReference<>();

    public synchronized void apply(Candidate candidate) {
        Objects.requireNonNull(candidate, "candidate");

        if (candidate.releaseId() == null
                || !candidate.releaseId().matches("cfg-[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid release ID");
        }
        if (candidate.maxItems() < 1 || candidate.maxItems() > 1000) {
            throw new IllegalArgumentException("max-items is out of range");
        }

        String fingerprint = fingerprint(candidate.maxItems());
        Active previous = active.get();

        if (previous != null
                && previous.policy().releaseId().equals(candidate.releaseId())) {
            if (!previous.evidence().effectiveFingerprint().equals(fingerprint)) {
                throw new IllegalArgumentException("Release ID was reused");
            }
            return;
        }

        Evidence evidence = new Evidence(
                candidate.releaseId(), fingerprint, Instant.now());

        active.set(new Active(candidate, evidence));
    }

    public Evidence evidence() {
        return requireActive().evidence();
    }

    public Decision decide(int itemCount) {
        Active snapshot = requireActive();
        boolean accepted = itemCount > 0
                && itemCount <= snapshot.policy().maxItems();
        return new Decision(snapshot.policy().releaseId(), accepted);
    }

    private Active requireActive() {
        Active snapshot = active.get();
        if (snapshot == null) {
            throw new IllegalStateException("No policy has been applied");
        }
        return snapshot;
    }

    private static String fingerprint(int maxItems) {
        String canonical = "order-policy/v1\nmaxItems=" + maxItems + "\n";
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(canonical.getBytes(StandardCharsets.UTF_8));
            return "sha256:" + HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(exception);
        }
    }
}
```

Here:

- Invalid data is rejected before replacing `active`.
- Policy and Evidence are kept in the same snapshot.
- A request reads the snapshot once, so the release ID in the result matches the policy used for that decision.
- Receiving the same ID and same content again does not alter `appliedAt`.
- Same ID with different content is caught when compared against current state.

The release process must still control ID reuse across full history; this small component is not a release history store.

Never maintain a separate `lastRefreshSucceeded=true` flag and treat it as evidence for all beans. For database pools or HTTP clients, publish Applied only after the new resource has been prepared, verified, and switched into active use properly.

### 5.2. Business Path Using the Exact Same Snapshot

```java
package demo.config;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public final class OrderPolicyController {

    private final RuntimePolicy runtime;

    public OrderPolicyController(RuntimePolicy runtime) {
        this.runtime = runtime;
    }

    @GetMapping("/orders/eligibility")
    public RuntimePolicy.Decision eligibility(
            @RequestParam("items") int items) {
        return runtime.decide(items);
    }
}
```

With `max-items=20`, a request for 30 items returns `accepted=false`. With `max-items=50`, the same request returns `accepted=true`. This API path belongs to the illustrative application, not a built-in Spring endpoint.

The result includes the release ID the request used. This helps when switching configuration while requests are in flight: a request starting on the old snapshot can finish with that snapshot even if the observability endpoint already shows the new version.

## 6. Load the Same Document Before Publishing Applied

To give the example a clear data path, the application reads `policy.properties` directly from the ConfigMap volume. It does not assume Spring automatically recognizes an arbitrary file inside a ConfigMap.

The loader runs at application startup and when receiving the selected refresh event:

```java
package demo.config;

import java.io.IOException;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.cloud.context.scope.refresh.RefreshScopeRefreshedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public final class MountedPolicyLoader implements ApplicationRunner {

    private final RuntimePolicy runtime;
    private final Path path = Path.of("/etc/orders-policy/policy.properties");

    public MountedPolicyLoader(RuntimePolicy runtime) {
        this.runtime = runtime;
    }

    @Override
    public void run(ApplicationArguments arguments) throws IOException {
        reload();
    }

    @EventListener(RefreshScopeRefreshedEvent.class)
    public void afterRefresh() throws IOException {
        reload();
    }

    public synchronized void reload() throws IOException {
        String document = Files.readString(path, StandardCharsets.UTF_8);
        Properties properties = new Properties();
        properties.load(new StringReader(document));

        RuntimePolicy.Candidate candidate = new RuntimePolicy.Candidate(
                properties.getProperty("release-id"),
                Integer.parseInt(properties.getProperty("max-items")));

        runtime.apply(candidate);
    }
}
```

The loader reads a single document into memory, parses the candidate, and calls `apply()`. A failed read or invalid candidate does not alter the previously active snapshot. When no valid policy exists at startup, runner failure must be handled as a startup failure, not by fabricating a fake successful version.

`reload()` is serialized within the loader. For an asynchronous source-loading implementation, apply ordering must also be preserved to prevent an older load finishing late and overwriting a newer one. Opaque release IDs are insufficient for self-ordering; use an orchestrator-managed generation or re-read the current source through a single-owner queue.

`RefreshScopeRefreshedEvent` is a Spring Cloud Context event. RefreshScope source code shows that refreshing emits the corresponding event; the application must still choose the adapter and verify behavior on the actual release. [RefreshScope](https://github.com/spring-cloud/spring-cloud-commons/blob/main/spring-cloud-context/src/main/java/org/springframework/cloud/context/scope/refresh/RefreshScope.java).

In this example, the listener proactively invokes the loader. This does not mean an arbitrary Spring event automatically proves every bean was recreated or every resource switched versions.

Do not place `RuntimePolicy` in `@RefreshScope` in this design: it is the holder of active state and evidence across refreshes. If using another bean mechanism, ensure the Applied recorder shares the same lifecycle and contract as the monitored resource.

The example only retains successful application evidence. A production operations system should also record the latest attempt, redacted error code, and rejected candidate status, while leaving `applied.releaseId` unchanged when an attempt fails.

## 7. Exposing a Dedicated Observability Endpoint

### 7.1. Endpoint Reads from Runtime, Not by Re-reading the Source

```java
package demo.config;

import java.time.Instant;
import java.util.Map;
import java.util.UUID;

import org.springframework.boot.actuate.endpoint.annotation.Endpoint;
import org.springframework.boot.actuate.endpoint.annotation.ReadOperation;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
@Endpoint(id = "configrevision")
public final class ConfigRevisionEndpoint {

    private final RuntimePolicy runtime;
    private final String podName;
    private final String podUid;
    private final String namespace;
    private final String processInstanceId = UUID.randomUUID().toString();

    public ConfigRevisionEndpoint(
            RuntimePolicy runtime, Environment environment) {
        this.runtime = runtime;
        this.podName = environment.getRequiredProperty("POD_NAME");
        this.podUid = environment.getRequiredProperty("POD_UID");
        this.namespace = environment.getRequiredProperty("POD_NAMESPACE");
    }

    @ReadOperation
    public Map<String, Object> read() {
        RuntimePolicy.Evidence evidence = runtime.evidence();
        return Map.of(
                "application", "orders",
                "namespace", namespace,
                "podName", podName,
                "podUid", podUid,
                "processInstanceId", processInstanceId,
                "scope", "order-policy",
                "applied", evidence,
                "observedAt", Instant.now().toString());
    }
}
```

`processInstanceId` is generated per run of the observability component and remains constant across requests. In this design, the endpoint is also not inside RefreshScope.

Spring Boot supports custom Actuator endpoints via `@Endpoint` and `@ReadOperation`. With the default base path, the ID above exposes `/actuator/configrevision` when permitted and exposed. This is an application-built endpoint, not built into Spring Cloud Kubernetes. [Custom Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.implementing-custom).

### 7.2. Configuring and Securing the Management Path

Minimal configuration example for this lesson's observability and refresh paths:

```yaml
spring:
  application:
    name: orders
management:
  server:
    port: 9090
  endpoints:
    web:
      exposure:
        include: health,configrevision,refresh
  endpoint:
    configrevision:
      cache:
        time-to-live: 0ms
```

Spring Cloud Context dependencies and auto-configuration are required to provide the appropriate refresh endpoint. The exposure line does not create the endpoint if the underlying feature is missing.

In a practice environment, use configured authentication so that:

- Observers can only GET status.
- Orchestrators can POST refresh when needed.
- Management paths are not exposed via business ingress.
- Full `Environment`, `/env`, or `/configprops` are never dumped as version reports.

Exposure controls which endpoints are bound to the protocol; it does not replace HTTP authorization. Configure Spring Security, mTLS, or an equivalent protection layer matching the real architecture.

Caching on proxies or collectors must also be handled properly. Valid JSON cached from a dead process is not current evidence. Record the timestamp when the collector receives the report; do not solely trust the application's self-reported timestamp.

## 8. Mounting the ConfigMap Volume and Identifying the Pod

The following is a Deployment snippet to merge with your existing image, selector, and configuration. It is not a complete manifest to deploy an application from scratch.

```yaml
spec:
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: orders
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 9090
          env:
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
          volumeMounts:
            - name: order-policy
              mountPath: /etc/orders-policy
              readOnly: true
      volumes:
        - name: order-policy
          configMap:
            name: orders
            items:
              - key: policy.properties
                path: policy.properties
```

Standard ConfigMap mounts update via Kubernetes propagation mechanics. Data injected via environment variables does not automatically change for a running container; `subPath` mounts likewise do not receive ConfigMap updates that way. [Updating ConfigMaps in Pods](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically).

In this example, the volume changing is only the Observed milestone. The loader must run and the candidate must be accepted for the Applied milestone to change.

If using environment variables for policy, choose rollout rather than expecting hot refresh to rewrite environment variables. If using immutable versioned ConfigMap names, reconcile both the source reference in the Pod template and application evidence.

Never pass a desired revision via an environment variable and return that exact environment variable as Applied. Two quantities having the same character string do not constitute evidence of the apply step.

## 9. Configuration Watcher Is a Trigger Path, Not Final Confirmation

The update flow can be illustrated as follows:

```mermaid
sequenceDiagram
    participant P as Releaser
    participant K as Kubernetes
    participant W as Configuration Watcher
    participant A as Application per Pod
    participant O as Observer

    P->>K: Publish ConfigMap and release target
    K-->>A: Propagate volume data
    K-->>W: Watched source changed
    W->>A: Send refresh notification per config
    A->>A: Read, validate, and swap snapshot
    O->>A: Read configrevision per Pod
    A-->>O: UID, process ID, and Applied
    O->>O: Reconcile target and inventory
```

Volume propagation and watcher notification branches can execute on different timelines. If the listener reads the file before the volume contains r2, it may validly re-read r1. A completed refresh still has not brought that Pod to r2.

Configuration Watcher supports notifications over HTTP or Spring Cloud Bus; documentation covers configuring a delay before refreshing for mounted sources. Verify namespace, labels, application name, management port, and delivery mechanism for your active release. [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

A fixed delay is merely a timing coordination aid, not proof that kubelet has finished projecting data on every node. For stricter operational requirements, reconcile and perform bounded retries for Pods not yet matching target, or choose a more suitable source-reading path.

This lesson's loader code **does not include its own retry loop when files arrive late**. The hands-on procedure below checks the source first and re-triggers refresh when needed. When adapting this pattern to a real system, design that reconciliation loop and rate-limit it within budget.

If the watcher uses discovery port 8080 while Actuator listens on 9090, configure the proper management path according to the watcher version's mechanism. HTTP 404, 401, 403, or timeout at this step is not evidence that the candidate was rejected by validation.

Spring Cloud Context also has specific behaviors for bean refresh: a bean in RefreshScope may only be recreated on next invocation, and some resources do not support refresh as expected. For stateful resources like pools, place the Applied confirmation point after the step that actually switches them into use. [Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

If the application only reads mounted files and receives HTTP notifications, it does not necessarily need API permissions to read ConfigMaps or Secrets. Configuration Watcher and the observer use separate identities and RBAC according to their functions.

## 10. Reconciling All Pods and Defining Convergence

### 10.1. Fetching Inventory Independently of the Application Endpoint

The Pod list source must come from Kubernetes or a trusted orchestrator. Do not sample repeatedly through a Service and treat the response count as the number of verified replicas: load balancing, keep-alive, or affinity can route many requests to the same Pod.

For each inventory item, retain namespace, Pod name, UID, owner/cohort, readiness, terminating status, and process identity received from the endpoint. Define upfront how to handle draining old Pods, not-ready new Pods, and canary cohorts.

Example where the stable cohort target is `cfg-r2/H2`:

| Pod | Ready | Applied report | Reconciliation status |
| --- | --- | --- | --- |
| a | Yes | cfg-r2/H2 | Matches target |
| b | Yes | cfg-r1/H1 | Not matched yet |
| c | Yes | cfg-r2/H1 | ID matches but fingerprint differs |
| d | No | Unreachable | Missing evidence |

Never drop d from results and declare "every responding Pod is correct." The target set, expected replica count, and missing-data cases must be presented together.

### 10.2. Completion Criteria for an Update Batch

Example policy for this lesson:

1. Target release and fingerprint for each cohort are pinned for the check cycle.
2. Replica count and workload status meet deployment requirements.
3. Every Pod in the set confirms a fresh report, matching UID, and matching scope.
4. Each report matches its cohort's target.
5. No Pods are unaccounted for due to access errors or inventory changes.
6. Conditions hold steady across at least three checks spaced five seconds apart.

Those three checks cover a ten-second span between first and last; this is a practice policy, not a cluster-wide consistency guarantee or universal default.

Never allow an empty target set to make "all match" evaluate to success. A Deployment expecting three replicas with zero observable Pods is a capacity or missing-evidence failure.

In a canary rollout, stable and canary may intentionally run different releases. Reconcile per declared cohort; simply counting two revisions system-wide is insufficient to conclude an error.

### 10.3. Time-Bounded Verification Loop

```text
target = captureReleaseContract()
deadline = now + convergenceBudget

while now < deadline:
    if releaseContractWasSuperseded(target):
        stopAndReevaluateTarget()

    inventory = listOwnedPodsAndWorkloadState()

    reports = fetchEachPodWithBoundedConcurrency(inventory)

    for pod in inventory:
        report = reports[pod.uid]
        classify:
            missing or request failed        -> UNKNOWN
            UID or scope does not match      -> INVALID_EVIDENCE
            process identity changed         -> NEW_PROCESS_RECHECK
            report is stale                  -> STALE_EVIDENCE
            revision or fingerprint differs  -> MISMATCH
            otherwise                        -> MATCH

    evaluateReplicaCountReadinessAndCohorts()

    if everyGateIsSatisfiedForStableWindow():
        return PASS

    waitWithinPollingBudget()

return FAIL_WITH_PER_POD_EVIDENCE
```

Bound concurrency, timeouts, and retries so observation does not overload management endpoints. If the Pod set changes, refresh inventory and re-evaluate; only drop a UID from the set after confirming lifecycle completion and cohort policy.

If HPA changes the replica count during this batch, new Pods must also be bound to the right target. Do not freeze the initial list of three Pods and miss the fourth replica that just joined service.

Measure convergence duration on the orchestrator's clock: from target publication to the qualifying observation. The application's `appliedAt` is useful for diagnostics, but skew between unsynchronized clocks can distort timestamp subtraction.

## 11. Hands-On Per-Pod Observation

### 11.1. Environment Prerequisites

Prepare the test application `orders` with the illustrative classes, a component-scanned package, three replicas in namespace `config-lab`, the ConfigMap from section 2, and the volume from section 8.

The management path must be protected by the environment's available mechanism. This lesson uses examples with separately provisioned bearer tokens for read and refresh permissions; never embed tokens in source code or command history. If the environment uses mTLS or another mechanism, adjust authentication accordingly.

Application readiness must match the requirement of already having a valid policy. The commands below are practice guides and do not deploy the full image, Service, security, or Configuration Watcher.

### 11.2. Listing Pods

In PowerShell:

```powershell
$ns = 'config-lab'
$inventoryJson = kubectl -n $ns get pods -l app=orders -o json
if ($LASTEXITCODE -ne 0) {
    throw 'Failed to read Pod inventory'
}

$inventory = $inventoryJson | ConvertFrom-Json
$columns = @(
    @{Name='Name'; Expression={$_.metadata.name}}
    @{Name='UID'; Expression={$_.metadata.uid}}
    @{Name='Phase'; Expression={$_.status.phase}}
    @{Name='Terminating'; Expression={$_.metadata.deletionTimestamp}}
)
$inventory.items | Select-Object -Property $columns

$selectedPod = $inventory.items |
    Where-Object { -not $_.metadata.deletionTimestamp } |
    Select-Object -First 1

if ($null -eq $selectedPod) {
    throw 'No Pod available to observe'
}

$podName = $selectedPod.metadata.name
$selectedPod.metadata.uid

kubectl -n $ns port-forward ("pod/" + $podName) 19090:9090 18080:8080
```

In a practice environment, verify the selector selects only the target workload; environments with broad selectors must also verify owner relationships.

Keep this window running to tunnel to the selected Pod. This is a per-Pod diagnostic path, not a way to generate benchmark load.

### 11.3. Reading Process Evidence

In a second window:

```powershell
if ([string]::IsNullOrWhiteSpace($env:CONFIG_READ_TOKEN)) {
    throw 'Read credential provisioned for the test environment is required'
}

$readHeaders = @{
    Authorization = 'Bearer ' + $env:CONFIG_READ_TOKEN
}

$report = Invoke-RestMethod -Uri 'http://127.0.0.1:19090/actuator/configrevision' -Headers $readHeaders -TimeoutSec 5
$report | ConvertTo-Json -Depth 5
```

Match `podUid` against the selected Pod. Also record `processInstanceId`; if the container restarts, never reuse the old report for the new process.

With r1, the illustrative business API should return `accepted=false` when `items=30`:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/orders/eligibility?items=30' -Headers $readHeaders -TimeoutSec 5
```

The test environment's read credential needs permission to access the corresponding test API. If the system uses separate credentials for business APIs, use the appropriate credential instead of the observation token.

### 11.4. Publishing r2 with Non-Secret Data

PowerShell example preserving the label used by the watcher:

```powershell
$policyDocument = @'
release-id=cfg-r2
max-items=50
'@

$updatedConfig = @{
    apiVersion = 'v1'
    kind = 'ConfigMap'
    metadata = @{
        name = 'orders'
        namespace = 'config-lab'
        labels = @{
            'spring.cloud.kubernetes.config' = 'true'
        }
    }
    data = @{
        'policy.properties' = $policyDocument
    }
}

$updatedConfig | ConvertTo-Json -Depth 5 | kubectl apply -f -
if ($LASTEXITCODE -ne 0) {
    throw 'Failed to publish ConfigMap'
}
```

In a GitOps-managed system, modify the authoritative source following the system's workflow to avoid two actors writing concurrently. The manifest above is solely an update method for an isolated practice environment.

Record this batch's target as cfg-r2 with max-items=50. Publishing the ConfigMap only completes the source change step.

### 11.5. Separating Observed from Applied

With permitted diagnostic permissions in the test environment, read the non-secret policy file in the right container:

```powershell
kubectl -n config-lab exec $podName -c orders -- cat /etc/orders-policy/policy.properties
```

This command uses the `podName` variable from the inventory window; if running in another window, select the exact Pod again. Never use this same method to dump Secrets.

If the file is already r2 while the endpoint still reports r1, the Pod has received the source but has not applied it yet. If the file is still r1, investigate propagation rather than immediately concluding the runtime rejected r2.

When no automatic watcher exists, or when re-checking after a delayed file arrival, an actor with write permission executes:

```powershell
if ([string]::IsNullOrWhiteSpace($env:CONFIG_REFRESH_TOKEN)) {
    throw 'Refresh credential provisioned for the test environment is required'
}

$refreshHeaders = @{
    Authorization = 'Bearer ' + $env:CONFIG_REFRESH_TOKEN
}

$refreshRequest = @{
    Method = 'Post'
    Uri = 'http://127.0.0.1:19090/actuator/refresh'
    Headers = $refreshHeaders
    ContentType = 'application/json'
    Body = '{}'
    TimeoutSec = 10
}
Invoke-RestMethod @refreshRequest
```

Then re-read configrevision and the business API. With snapshot r2, the decision for 30 items should have `releaseId=cfg-r2` and `accepted=true`.

A single POST to the port-forwarded Pod tests only that Pod. An automatic watcher must also be verified for target coverage; never extrapolate that all replicas have completed.

### 11.6. Comparing Both ID and Fingerprint

Following the Java sample's normalization rules, you can compute the target fingerprint in PowerShell:

```powershell
$expectedRevision = 'cfg-r2'
$canonical = 'order-policy/v1' + [char]10 + 'maxItems=50' + [char]10

$sha = [System.Security.Cryptography.SHA256]::Create()
try {
    $digest = $sha.ComputeHash(
        [System.Text.Encoding]::UTF8.GetBytes($canonical)
    )
    $expectedFingerprint = 'sha256:' +
        [System.BitConverter]::ToString($digest).Replace('-', '').ToLowerInvariant()
} finally {
    $sha.Dispose()
}

$report = Invoke-RestMethod -Uri 'http://127.0.0.1:19090/actuator/configrevision' -Headers $readHeaders -TimeoutSec 5
$revisionMatches = $report.applied.releaseId -ceq $expectedRevision
$fingerprintMatches = $report.applied.effectiveFingerprint -ceq $expectedFingerprint

[pscustomobject]@{
    Pod = $report.podName
    UID = $report.podUid
    Process = $report.processInstanceId
    RevisionMatches = $revisionMatches
    FingerprintMatches = $fingerprintMatches
}
```

In practice, the release pipeline should generate the fingerprint contract using the same version-controlled rules. Do not let each collector guess normalization rules independently.

Stop the tunnel with `Ctrl+C`, pick the next Pod, and repeat. Build a complete table against inventory, including failed or unresponsive Pods. Automation follows the reconciliation loop principles in section 10.

### 11.7. Testing Invalid Candidates, Restarts, and Rollback

Scenarios to verify:

| Action in test environment | Expected result |
| --- | --- |
| Publish cfg-r3 with max-items=0 then trigger loader | Candidate rejected; Applied remains the previous valid version |
| Resend r2 with identical content | Behavior unchanged and appliedAt not reset merely due to duplicate notification |
| Change content while keeping the active release ID | ID contract violation detected |
| Restart a container | Evidence regenerated for the new processInstanceId |
| Delete and recreate a Pod | Inventory has a new UID; reports from old UID are excluded |
| Controlled rollback to 20-item policy | Every target Pod applies the selected content and behavior reverts to rejecting 30 items |
| Block read permission to one Pod's endpoint | That Pod enters UNKNOWN state and is not dropped from checks |

When choosing a new release for rollback, e.g. cfg-r4 containing max-items=20, the release record should mark it as a rollback release. Reconcile against target cfg-r4, rather than continuing to wait for cfg-r2.

## 12. Metrics and Alerting on Configuration Drift

The names below are custom design suggestions, not default metrics guaranteed by Spring Cloud Kubernetes:

| Metric or signal | Appropriate place to compute |
| --- | --- |
| `app_config_apply_total{scope,result}` | Application, with a bounded set of result values |
| `app_config_last_success_timestamp_seconds{scope}` | Application |
| `app_config_target_match{namespace,pod,scope}` | Collector holding both target and application evidence |
| Latest report reception timestamp | Collector |
| Pod missing reports or mismatched UID | Collector reconciling against inventory |
| Convergence duration by cohort | Release orchestrator |

Do not use an old `last_success` timestamp as the sole alert condition: configuration can remain unchanged for weeks and still be valid. Alerts must account for whether the target changed, report freshness, and reconciliation status.

Illustrative alert conditions:

- A Pod in the cohort does not match target after a 60-second budget.
- Reports show the same release ID with different fingerprints.
- A Pod requiring verification has an unreachable endpoint.
- A new replica or process lacks valid applied evidence.
- Candidate rejection rate rises during a release.

Sixty seconds is an example budget and must be chosen based on delivery mechanism and business requirements.

Distinguish `match=0` from missing series or scrape failures. If you only check existing series, a Pod losing telemetry can vanish from alerts. Use inventory and collection status to catch that case.

Keep detailed revision and fingerprint data in the endpoint or an appropriate evidence store. Every label combination creates a time series; putting every revision, hash, request ID, or process ID into labels can rapidly explode cardinality. [Metric labels and cardinality](https://prometheus.io/docs/practices/naming/#labels).

## 13. Security, Readiness, and Drift Investigation

Version records must whitelist exposed fields. Never return full configuration, Secrets, connection strings containing credentials, or raw source contents merely for convenient comparison.

Component permissions should be separated by function:

- **Application:** receives configuration and self-reports runtime state; needs no permission to patch Pod annotations to prove application.
- **Watcher:** reads/watches required sources and sends notifications to authorized targets.
- **Collector:** reads inventory and queries status endpoints; should not automatically be permitted to POST refresh or read Secrets.
- **Releaser:** publishes targets and updates sources via authorized workflows.

Do not copy all Configuration Watcher permissions onto the application or collector ServiceAccount. DiscoveryClient and Spring Cloud LoadBalancer can help locate instances, but discovery lists do not necessarily include not-Ready Pods needing investigation; Kubernetes inventory must still be reconciled against the target.

Readiness must reflect the serving contract. Without a valid policy, the application should not accept work requiring that policy. If an old valid policy remains active during an update, it may continue serving within the allowed transition window. Strict instant-sync or special security configurations may require tighter rules.

Never automatically turn every observed drift into a liveness failure. Mass restarts can cause capacity loss and mask the root cause.

| Symptom | Investigation branch |
| --- | --- |
| ConfigMap changed, file unchanged | Volume projection, mount, subPath, and source scope |
| File changed, Applied unchanged | Loader did not run, refresh arrived early, validation or apply error |
| Environment has r2, resource still uses r1 | Binding, bean lifecycle, caches, or resource not yet transitioned |
| POST refresh returns 401/403 | Authentication and authorization on management path |
| POST refresh returns 404 or timeout | Whether endpoint exists/is exposed, base path, port, and networking |
| Applied matches but behavior is wrong | Confirmation hook placed wrong, code paths still reading old state, or incomplete scope |
| Same ID, different fingerprints across Pods | Different overrides, inconsistent content, or ID reuse |
| One Pod has no report | Separate application failure, network error, observation permissions, and inventory changes |
| Dashboard still reports old version after restart | Report cache, process identity, or stale observation data |
| Deployment rolled back but policy did not revert | Same-named ConfigMap was not reverted or current source still holds higher precedence |

## 14. Completion Record for an Update Batch

Reports should store enough detail to explain conclusions later:

```text
Release batch ID and cohort:
Configuration scope:
Target revision and fingerprint:
Source reference, namespace, and source version if any:
Target publication timestamp:
Expected replica count and readiness policy:

Per Pod:
    name / UID / processInstanceId
    applied revision / fingerprint
    appliedAt / collector reception timestamp
    status MATCH / MISMATCH / UNKNOWN
    functional check or related resource results

Convergence timestamp:
Observed stability window:
Remaining failing Pods or policy-excluded Pods:
Evidence limitations and follow-up actions:
```

Conclude completion only within the verified scope: the right cohort, right Pod set, right policy, and right timestamp. For resources with complex lifecycles, include evidence of actual usage of that resource.

Self-check questions:

- Why is `kubectl get configmap` insufficient to prove all Pods are using the new version?
- If reading via a Service ten times all shows r2, how many Pods have been verified?
- Why is `processInstanceId` needed alongside Pod UID?
- What possibilities are indicated by the same release ID with different fingerprints?
- During a refresh, is a request holding snapshot r1 while the endpoint already reports r2 always an error?
- If one Pod's endpoint is unreachable, how should the convergence criteria handle it?
- When rolling back, how do you distinguish returning to a valid old configuration from a Pod unintentionally lagging behind?
