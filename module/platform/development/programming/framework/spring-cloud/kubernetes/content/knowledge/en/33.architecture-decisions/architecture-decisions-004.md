# Choosing Startup-Loaded Configuration vs. Dynamic Updates

In the **Architecture Decisions** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson helps choose when to apply configuration to a Spring application: loading a fixed set of values at startup, or accepting changes while the process is serving.

Decide per property group. Configuration tied to the lifecycle of the server, a resource, or a long-running task typically needs an explicit application boundary. Dynamic updates fit when the application can safely validate, switch to, and use new values, while observing and recovering when a subset of replicas has not yet updated.

This choice involves ConfigMaps, Secrets, Spring Cloud Kubernetes PropertySource, and Configuration Watcher, yet does not imply enabling every feature in the module. DiscoveryClient and Spring Cloud LoadBalancer have their own discovery data lifecycles; a Pod list change is not a reason to automatically refresh all application configuration.

## 1. Separate the Configuration Source from the Application Timing

There are two independent questions:

1. Where is the data retrieved from: files, environment variables, ConfigMap/Secret via API, or another system?
2. When and by what mechanism does the application apply new data?

| Data-retrieval path | Applied only at startup | Can participate in dynamic updates with an appropriate mechanism |
| --- | --- | --- |
| ConfigMap/Secret injected as environment variables | New processes receive the supplied value set | Cannot mutate environment variables of the current running process |
| Mounted files | Application reads once and holds the value set | Must have a way to re-read, validate, and apply data |
| PropertySource via Kubernetes API | Provider loads at startup | Requires a notification/reload mechanism and consumers supporting updates |
| Application-managed source | Loads a valid version when creating process/task | Application owns the entire application protocol |

Kubernetes does not automatically modify environment variables of a running container when the source ConfigMap changes. Pods created later may receive different values from older Pods if both reference a source modified in place. [Updating Configuration via a ConfigMap](https://kubernetes.io/docs/tutorials/configuration/updating-configuration-via-a-configmap/)

Conversely, files under a volume can update while a bean retains the value read in its constructor. Having new data available and using new data are two distinct milestones.

In this lesson:

- **Startup-loaded**: a property group locked for a defined process or resource lifecycle; changes take effect when a new lifecycle starts.
- **Dynamic update**: a running process adopts a new configuration version for subsequent uses without restarting the JVM.

A controller that detects a change and restarts the application still applies configuration through a fresh startup. Do not call that proof of in-place refresh merely because the restart was automated.

## 2. Classify Property Groups Before Selecting a Mechanism

The same application can use both approaches.

| Property group | Lifecycle question | Evaluation direction |
| --- | --- | --- |
| Server port, framework initialization config | Can the component re-read and reconfigure? | Usually tied to startup or recreating the component |
| URL, driver, and connection pool structure | How are open connections handled? | Needs a resource replacement process or verified rollout |
| Per-request processing limits | Can new requests use new values independently? | Potential candidate for dynamic updates |
| A rule group spanning multiple keys | Can individual keys change separately? | Must validate and apply as a whole group |
| Parameters of a long-running task | Must the task keep one version until completion? | Capture one value set per task; apply new version at a clean boundary |
| Credentials or certificates | How do the library and target system support replacement? | Design a dedicated rotation procedure |
| Properties read by multiple code versions | Is the new schema compatible with old code? | Check contracts during both rollout and refresh |

"Usually" in the table is not a rigid boundary of every library. A client with an API to safely change timeouts differs from one that only reads timeout during instance creation. Decisions must be based on the actual implementation and version.

Catalog each group:

```text
Group: policy.*
Consumer: request handler
Application boundary: before starting a new request
Validity conditions: limit within allowed range, all related keys present
Consistency level: one request uses one set of values
Policy when new version is invalid: retain the accepted version if the contract permits
```

This catalog is far more useful than a global `dynamic=true` flag for the whole application, because it states exactly what is allowed to change and when.

## 3. The Startup-Loaded Approach: One Configuration Set per New Lifecycle

### 3.1. When this approach fits

Prefer evaluating startup-loaded configuration when:

- Changes are infrequent or the current rollout process meets the effective-time budget.
- Properties bind to resources that are hard to swap safely inside a running process.
- Exact reproducibility of code and config per replica is needed.
- Tasks must keep the same parameters throughout their lifecycle.
- Operations wants to use existing release, readiness, and rollback workflows.

You do not need to rebuild the image just to change externalized application configuration. You can keep the image and change the config source or reference, then create new Pods through the release workflow.

### 3.2. Tie configuration to a traceable version

Example of a ConfigMap holding dummy data:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime-v17
  namespace: shop
immutable: true
data:
  POLICY_VERSION: "policy-v17"
  POLICY_LIMIT: "40"
```

The following fragment sits in the application's Deployment:

```yaml
spec:
  template:
    spec:
      containers:
        - name: app
          envFrom:
            - configMapRef:
                name: orders-runtime-v17
```

The application maps these variables into corresponding properties, such as `policy.version` and `policy.limit`, and validates them before serving. This is an illustrative snippet, not a complete Deployment.

When releasing the next configuration version:

1. Create `orders-runtime-v18` with validated contents.
2. Change the reference in the Pod template to the new name.
3. Roll out with the designed readiness and availability strategy.
4. Confirm each new Pod receives the right version.
5. Keep the old configuration version for the required rollback window.

`immutable: true` prevents modifying the data contents of that object. It does not forbid someone with permissions from deleting and recreating the resource; naming and permission processes must still ensure versions retain their contents. [Immutable ConfigMap](https://kubernetes.io/docs/concepts/configuration/configmap/#immutable-configmaps)

Changing the Pod template causes the Deployment to perform a rollout. Editing the data of a referenced ConfigMap alone does not trigger a Deployment rollout. [Conditions Triggering a Rollout](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#updating-a-deployment)

### 3.3. Limitations to accept

A rolling update can create a window where old Pods and new Pods serve concurrently. Thus startup loading does not automatically give atomicity across all replicas either.

Define:

- Are two configuration versions permitted to coexist?
- Do in-flight requests continue using the old value set?
- What must new Pods verify before receiving traffic?
- Are old and new code and config schemas compatible during the transition?

If two active versions cannot coexist, design an application coordination mechanism or separate traffic switch. Simply picking startup over refresh does not solve that requirement.

## 4. The Dynamic Update Approach: A Stream for Accepting New Configuration

### 4.1. When dynamic updates are worth considering

Dynamic updates bring value when application timing must be decoupled from rollouts, the property scope can change safely, and operational benefits justify building observability and recovery mechanisms.

For instance, a group of request-processing parameters needs adjustment on short notice. If each request can use a complete value set and changing it does not disrupt in-flight tasks, that group may suit dynamic updates.

Change frequency is not the sole criterion. A rare change needing rapid response may still call for this mechanism; a parameter changing often yet tied to resources not supporting replacement still requires a different workflow.

### 4.2. Distinguish notification, source loading, and application

```mermaid
flowchart LR
    P["Publish new configuration"] --> D["Detect or receive notification"]
    D --> R["Read new data"]
    R --> C["Build candidate snapshot"]
    C --> V{"All keys present, right types, right schema and rules?"}
    V -->|"Valid"| A["Accept at designed boundary"]
    V -->|"Invalid"| X["Reject and record error"]
    A --> O["Observe behavior and version per replica"]
```

The diagram describes an application contract the system must guarantee. Do not assume every step—especially validation and preserving the previous good snapshot—is already implemented by an annotation.

Spring Cloud Kubernetes Configuration Watcher can send notifications via HTTP refresh or Spring Cloud Bus. The application needs a path to retrieve new data and a mechanism to update consumers appropriately; a mounted file changing does not make Spring Boot reapply all configuration automatically. [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html)

If the source is a volume, notifications can arrive before data projected into files has updated. If the source is the API, you still must account for loading errors, permissions, and effective property sources.

### 4.3. Refresh has a specific scope and limitations

`@RefreshScope` uses proxies and invalidates cached targets so target objects are recreated on next access. A singleton that already copied a value does not automatically behave the same way. Spring Cloud also notes that `HikariDataSource` belongs to the group not refreshable through this mechanism. [Refresh Scope Boundaries](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#_refresh_scope)

Therefore, test **specific beans and resources** rather than only checking that the refresh endpoint returns 200.

With AOT/native image requirements, check support upfront. Spring Cloud Kubernetes 5.1 documentation notes AOT/native targets are not yet supported; do not use JVM test results to conclude another target shares the same capability. [Target Limitations in 5.1 Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/index.html#_aot_and_native_image_support)

## 5. Choose the Required Consistency Level

### 5.1. Consistency across keys within one processing unit

Suppose `policy.min`, `policy.max`, and `policy.version` belong to the same rule. If individual values are updated or read at different moments, a request could observe a combination that was never approved.

A sound design can build an immutable value object after validation and then swap the active reference. A request reads the value set once and uses it until completion.

Updating data inside the same ConfigMap only solves part of the problem at the source. It does not prove all fields on target beans and resources switched together.

### 5.2. Consistency of an in-flight task

For a long-running task, clearly define when the configuration version is locked:

- When the task starts.
- When each small unit of work starts.
- Or at a custom-designed transition boundary.

For example, a batch can store `policyVersion` in its execution metadata and continue with that version, while new batches use the newly accepted version. This is application policy; do not assume refresh knows this business boundary.

### 5.3. Consistency across replicas

Watcher sending notifications to multiple instances does not create a distributed transaction switching all of them simultaneously. One replica may be slow, lose connectivity, or reject the candidate.

Set a convergence deadline, such as a test goal: "all replicas in the observation scope apply the new generation within 45 seconds". This is a design requirement to measure, not a Watcher guarantee.

The time budget must account for change detection, visibility of new source data, notification delivery, application, and observation. Replicas failing to report acceptance must be counted as unconverged; do not exclude them from the sample to make results pass.

If the system cannot tolerate a two-version coexistence window, you need version-based coordination, task boundaries, or another suitable protocol. Both standard rolling updates and refresh fan-out must be re-evaluated.

## 6. Example of Accepting a Dynamic Snapshot in the JVM

The following Java 17 example illustrates the **business data acceptance** part. It is not a Spring Cloud Kubernetes provider and does not automatically register a refresh listener.

Assumed contract:

- `maxItems` is between 1 and 1000.
- `generation` is assigned in strictly increasing order by the application's publishing workflow.
- The same generation must have identical contents.
- Re-delivering the exact already-accepted version is a no-op.
- Each request reads the snapshot once.

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class PolicyStore {

    public record PolicySnapshot(
        long generation,
        String policyVersion,
        int maxItems
    ) {
        public PolicySnapshot {
            if (generation < 1) {
                throw new IllegalArgumentException(
                    "generation must be greater than or equal to 1"
                );
            }
            if (policyVersion == null || policyVersion.isBlank()) {
                throw new IllegalArgumentException(
                    "Missing policyVersion"
                );
            }
            if (maxItems < 1 || maxItems > 1000) {
                throw new IllegalArgumentException(
                    "maxItems is outside the allowed range"
                );
            }
        }
    }

    private final AtomicReference<PolicySnapshot> current;

    public PolicyStore(PolicySnapshot initial) {
        current = new AtomicReference<>(
            Objects.requireNonNull(initial)
        );
    }

    public PolicySnapshot snapshot() {
        return current.get();
    }

    public PolicySnapshot install(PolicySnapshot candidate) {
        Objects.requireNonNull(candidate);

        return current.updateAndGet(previous -> {
            if (candidate.equals(previous)) {
                return previous;
            }
            if (candidate.generation() <= previous.generation()) {
                throw new IllegalArgumentException(
                    "Stale candidate or conflicting generation"
                );
            }
            return candidate;
        });
    }
}
```

The configuration-loading adapter must read complete data, construct `PolicySnapshot`, and only then call `install`. If building the candidate is invalid or rejected, the policy reference in the example retains the previously accepted version.

The updater function of `AtomicReference` may be retried under thread contention, so do not place side effects such as opening connections, emitting events, or writing mandatory audit records inside the lambda. [AtomicReference.updateAndGet](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html#updateAndGet(java.util.function.UnaryOperator))

Request handling should hold one snapshot variable:

```java
PolicyStore.PolicySnapshot policy = policyStore.snapshot();
// Use policy.maxItems() and policy.policyVersion()
// for the entire selected processing unit.
```

The record in the example is immutable application-managed data, not a `@ConfigurationProperties` record assumed to be refreshable.

The limits of this pattern must remain explicit:

- Swapping the reference is atomic only within a single process.
- It does not cause other replicas to switch simultaneously.
- It does not replace preparing/draining stateful resources.
- It does not roll back the entire Spring Environment or other beans that changed earlier.
- It does not solve a new schema incompatible with old code.

If Spring already loaded a bad value into the Environment while the adapter kept the old business snapshot, observe both states. Do not call retaining the snapshot "application-wide configuration rollback".

### Generation and content version serve different purposes

For example, generation 17 uses content `policy-v17`, and generation 18 uses `policy-v18`. To restore v17 content, you can publish generation 19 with content restored from v17.

That preserves a monotonic publishing order without allowing an old notification to overwrite a newer version. This is a convention specific to the sample design; the publishing system must assign generations accurately.

Do not use `resourceVersion` or infer business policy ordering from Kubernetes metadata. Resource version belongs to the resource read/update/watch protocol; the business version lifecycle must be defined separately. [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/)

## 7. Rollback and Secret Handling Must Be Designed Upfront

| Aspect | Startup-loaded | Dynamic update |
| --- | --- | --- |
| Recovery unit | Artifact, source references, and compatible config version | A new publish/apply containing restored contents |
| Running targets | Old Pods can stay available under rollout strategy | Current processes must keep or switch back to a valid version |
| Evidence | New/restored Pods run the right code and config set | Each replica reports restored generation and behavior |
| Common pitfall | Deployment rollback does not restore sources modified in place | Reverting source data does not prove beans re-accepted it |

Deployment history only stores the Pod template portion of revisions. If a same-named source was edited in place, reverting to an old template does not automatically revert source contents. Keep versioned resources or store corresponding restoration capability. [Rolling Back a Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-back-a-deployment)

With dynamic updates, deleting a key must also be tested separately. Do not assume "key absent" equals an explicit disable value or that refresh clears every old value on target objects.

### A Secret is not just a string to rebind

Changing a database password or certificate can impact open connections and external systems. The workflow must define:

1. When new credentials are accepted by the target system.
2. The overlap period when old/new credentials are both valid, if any.
3. How clients/pools are recreated or updated within supported capabilities.
4. When to stop using and close old resources.
5. How to verify authentication with the new credentials before revoking old ones.

Reverting a Kubernetes Secret to an old value does not guarantee the target system still accepts those credentials. Never expose Secret contents in logs, metrics, or version-observation endpoints. [Secrets Good Practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/)

Secret volumes update eventually; `subPath` mounts do not receive automatic updates in the same way. Even after a file changes, the consuming library must still support re-reading and reapplying it. [Secrets via Volumes](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod)

## 8. Option Selection Matrix by Constraint

| Identified constraint | Points toward startup-loaded | Conditions to choose dynamic updates |
| --- | --- | --- |
| Effective timing | Rollout meets the allowed time window | Must decouple application timing from rollout and measured targets are met |
| Resource lifecycle | Objects only support safe creation at startup | Supported rebind/swap mechanism exists and handles active objects |
| Consistency | Locking one set per process or task fits | Clear acceptance boundaries and cross-key consistency exist |
| Multiple replicas | Existing rollout strategy is acceptable | Convergence window is acceptable or a coordination protocol exists |
| Validation | Checked before Pod is Ready | Runtime candidate validation and rejection policy exist |
| Recovery | Artifact/config set can be redeployed | Publish restored version and verify enough replicas accept it |
| Operations | Prefer using existing release workflow | Ownership exists for controller, endpoints, and config tracking |
| Version/target support | Startup fits current constraints | Library set, target, and beans genuinely support dynamic mechanism |

Do not turn this table into an arbitrary total score. A hard constraint—such as a resource not supporting replacement or an unsolved consistency requirement—can decide the option even when all other rows look attractive.

An application can also choose per group:

```text
runtime.*       -> load per process lifecycle
policy.*        -> accept new snapshot before next request
batch.*         -> capture at task start
credential.*    -> separate resource and authentication rotation process
```

Splitting groups or splitting files does not by itself guarantee refresh boundaries. Verify which sources enter the Environment, which beans rebind, and whether any path modifies a group intended to stay static.

## 9. Access Permissions, Health, and Observability

### 9.1. RBAC depends on the data-retrieval path

An application reading ConfigMaps via the API needs permissions for the chosen client/mode, even if reading only at startup. An application reading volumes needs no corresponding API permissions just to read files.

If using Watcher, distinguish the controller's identity from the application's identity. The controller may need watch and discovery permissions; the application still needs its own permissions if it loads API sources itself. [Permissions by Component](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html)

Kubernetes permissions do not replace HTTP authorization on the refresh endpoint. For the HTTP path, inspect exposure, caller identity, roles, CSRF where applicable, and real network paths. Simply configuring `include: refresh` does not complete administrative security policy. [Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)

### 9.2. Choose a policy when sources are unavailable

Separate two cases:

- **Fresh startup**: if required configuration cannot be loaded or is invalid, may the instance serve?
- **Already-running process**: may it continue using the accepted version, for how long, and for which operation types?

Retaining the previous good version is only appropriate when the contract allows it. If configuration has expired or a task strictly requires fresh data, enforce an explicit behavior such as rejecting that operation group or altering readiness by design.

Do not use the timestamp of the last content change to conclude the source is failing. Valid configuration may remain unchanged for a long time; last successful source check, last accepted version time, and active version are distinct pieces of data.

### 9.3. Measure applied configuration, not just published data

Observability data can include:

| Information | Purpose |
| --- | --- |
| Desired version/generation | Know which milestone the source published |
| Accepted version/generation per Pod | Detect unconverged replicas |
| Last successful source read | Distinguish unchanged data from inability to check the source |
| Last application attempt and rejection reason | Diagnose validation, schema, or stale data |
| Pod UID, process identity, restartCount | Distinguish in-place refresh from process replacement |
| Representative business behavior | Confirm consumers actually use the configuration |

Only export non-sensitive metadata; if putting versions into metric labels, control label cardinality.

Readiness should reflect the designed serving contract. Liveness should not fail by default simply because the controller or API server is temporarily unreachable while the application remains able to process requests. At the same time, a Ready Pod does not by itself prove every bean received the new configuration; separate configuration evidence is needed.

## 10. Combined Decision Example for orders-api

Suppose an application has six replicas and three configuration groups:

- `runtime.*`: parameters for creating connection resources.
- `policy.*`: item processing limit for new requests.
- Credentials: provisioned via the organization's Secret management process.

Operations already has rollouts meeting requirements for `runtime.*`. Meanwhile `policy.*` has a test target of converging within 45 seconds without replacing JVMs, accepting a two-version transition window.

A proposed approach is:

1. Keep `runtime.*` in versioned sources, applied via rollout.
2. Use ConfigMap PropertySource and Watcher for the `policy.*` notification/reload path if a PoC proves suitable.
3. Accept the policy group only after validation and at new-request boundaries.
4. Keep credentials in a separate rotation workflow.
5. Continue using DiscoveryClient/LoadBalancer per the current routing decision; do not change them merely to refresh policy.

When Kubernetes sources are imported via Config Data, check effective source precedence. Environment variables or command-line arguments with the same key can override imported data, causing ConfigMap changes to produce no behavioral change. [Kubernetes PropertySource Precedence](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html#_property_source_precedence)

A decision record might read:

```text
ADR: Configuration application timing for orders-api

Status: Proposed, pending verification

Decision
- runtime.*: per process lifecycle, using versioned configuration sources.
- policy.*: dynamic updates via validated snapshots.
- Credentials: separate resource rotation process.

Contract
- One request uses one policy snapshot.
- Accepts replicas running two versions during convergence.
- Test target: all six replicas apply within 45 seconds.
- Invalid candidates must not replace the accepted business snapshot.

Acceptance criteria
- Verify validation, duplicate events, stale versions, and missed notifications.
- Track active version on each Pod.
- Establish a way to publish restored contents.
- Prove update scope does not unexpectedly alter the runtime group.

Revisit when
- Changes are no longer safe at request boundaries.
- New resources or targets do not support the current mechanism.
- Requirements shift to simultaneous cutover across the entire system.
```

The 45-second target and value ranges in the example are hypothetical requirements. Only move the ADR to accepted once measurements and recovery evidence exist.

## 11. Verifying Both Approaches with Realistic Scenarios

The cases below are a practice plan, not pre-run output:

| Case | What to prove |
| --- | --- |
| New Pod with valid configuration | Correct source, types, and required keys before serving |
| New Pod with invalid configuration | Not Ready or fails per policy |
| Change only ConfigMap, keep Deployment | Do not confuse updating a source with triggering rollout |
| Publish valid dynamic update | Behavior per replica switches to new version within deadline |
| Out-of-range or missing-key candidate | Rejected per policy with observable reason |
| Duplicate notification or stale version | No duplicate side effects or backward overwrite |
| One replica loses connectivity | Detected as unconverged and recovery path verified |
| Long-running task in flight | Task keeps or switches version at the defined boundary |
| Restore previous contents | Code and config remain compatible; behavior re-verified |
| Rotate Secret | New connections use new credentials; old resources handled as planned |

For the startup approach, record the link between image digest, ConfigMap/Secret references, and code version. For the dynamic approach, capture replica scope, application version, before/after generation, and process identity.

Do not simply send multiple calls through a Service and conclude all replicas updated. Read directly or obtain equivalent evidence for each Pod in the defined scope; if Pods are replaced or autoscaled, document how the observation set is updated.

With mounted files, test right after the source changes, after the file updates, and after the application applies it. `subPath` mounts do not have the same automatic update behavior; test the actual file delivery path. [Use ConfigMap in a Pod](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/)

## 12. Exercises and Criteria to Finalize the Decision

Classify the following requirements, then write an approach and required evidence for each:

1. A multi-hour batch must retain the same parameter set from start to finish.
2. A processing limit must change for new requests on short notice.
3. A database URL read when creating the pool has no in-place replacement procedure yet.
4. A rule group must switch simultaneously across all replicas.
5. A credential is about to be revoked at the target system.
6. An application has fast rollouts, rare config changes, and no one operating Watcher yet.

Each answer should state the data source, consumer, application boundary, consistency level, failure behavior, and recovery method. Do not rely solely on how many times configuration changes per day.

Only finalize the approach once you have identified:

- Which properties load per new lifecycle and which are permitted to change in place.
- Implementations/versions/targets supporting the chosen application mechanism.
- Validation, schema, and handling of an invalid candidate.
- Policies for in-flight requests/tasks and convergence time across replicas.
- API permissions, management endpoint permissions, and operational ownership.
- Active applied versions observable across relevant replicas.
- Rollback or publishing restored versions verified with both code and external resources.
