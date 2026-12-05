# Behavior When New Configuration Is Invalid

In the **Configuration Updates** chapter of the **SPRING_CLOUD_KUBERNETES** module, a change is considered successfully applied only when the application can use the new configuration set according to contract. Kubernetes accepting the ConfigMap, a watcher sending a notification, or the refresh endpoint returning success is not enough to prove that.

Suppose `orders-service` is running stably with a `2s` read timeout. An update introduces `two-seconds`, or supplies a connect timeout exceeding the limit allowed by the application. You need to know whether the application will refuse to start, keep using the old value set, stop accepting work, or require recovery via rollout. The outcome must never depend accidentally on which bean happens to initialize first.

This lesson builds a response policy and an example of **validating candidates before swapping effective configuration**. Resource names, timeout values, and limits are all illustrative data. Integration details reference Spring Cloud Kubernetes and Spring Cloud Context 5.1.0; when practicing, use compatible Spring Boot, Spring Cloud, and starter versions from your project BOM.

## 1. Classify failures before deciding how to respond

“Invalid configuration” spans multiple levels:

| Error category | Example | Layer where detectable |
| --- | --- | --- |
| Invalid manifest/resource | Malformed field structure of ConfigMap | Kubernetes API or pre-deployment checks |
| Source unreadable | Wrong namespace, missing permissions, API connection failure | Kubernetes client and config loading mechanism |
| Type conversion failure | `read-timeout=two-seconds` | Binder or parser |
| Missing required data | Missing read timeout in a complete snapshot | Binding and validation |
| Out-of-bounds value | Zero or negative timeout | Contract validation |
| Inconsistent keys | Connect timeout exceeds read timeout per the illustrative app's policy | Cross-property relationship check |
| Version mismatch | New key ignored or rejected by older reader | App–configuration compatibility check |
| Resource initialization failure | Valid URL syntax yet client construction fails under that configuration | Client/pool preparation step |
| Failing operational behavior | Type-valid timeout causes excessive errors under real load | Canary, behavioral tests, and observability |

A ConfigMap can store the string `two-seconds` completely validly as a Kubernetes resource, while the application's binder fails to convert that string into a `Duration`. Kubernetes has no knowledge of the application's Java property contract. ConfigMap structure is described in [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Separate data errors from delivery errors as well. Retries can help with a brief network blip. They will not turn `two-seconds` into a valid duration, create missing RBAC permissions, or supply a forgotten required key.

## 2. Policy depends on whether the app already holds usable configuration

### At startup: no good value set exists yet to preserve

If required configuration is invalid and no explicitly designed fallback source exists, the application should stop initializing or not be considered ready to accept work.

Do not invent ad-hoc fallbacks such as zero timeouts, empty credentials, or localhost endpoints merely to let startup proceed. A fallback value makes sense only when it is itself a validated part of the contract.

With Spring Cloud Kubernetes' ConfigMap loader, you can configure:

```yaml
spring:
  cloud:
    kubernetes:
      config:
        fail-fast: true
        retry:
          enabled: false
```

This is only a fragment for the source-loading error policy, not a complete integration configuration.

`fail-fast` addresses loading errors within that mechanism's scope. It does not replace validation for types, value ranges, or business rules. Test separately what happens when a resource does not exist versus when the resource exists but lacks a key. See [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

For configuration beans bound at startup, registering `@ConfigurationProperties`, enabling validation with `@Validated`, and declaring constraints on required properties catches errors early. Spring Boot documents this mechanism in [Configuration Properties Validation](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.validation).

### At runtime: decide based on ability to continue serving

| Situation | Response options |
| --- | --- |
| New candidate is invalid, active config remains valid and permitted | Reject candidate; keep using old set; emit update-failure signal |
| New candidate is invalid, one feature can pause independently | Disable that feature by design; keep remaining functions running |
| Old config is no longer permitted for use | Stop accepting affected work or take the instance out of serving traffic |
| Old target/client was already destroyed during refresh | Do not assume an in-memory rollback path remains; execute recovery workflow |
| New values pass validation yet degrade behavior | Halt canary expansion and restore a known-good set |

For example, keeping an old timeout for a few extra minutes may be an acceptable policy for a client. Keeping a revoked credential or a disabled access policy may be unacceptable. Any decision to retain an old set needs bounded duration and scope, not an indefinite fallback.

In the remainder of this lesson, the example adopts this policy: **if a valid timeout configuration is already active, invalid update data does not replace the active set**.

## 3. Keep desired data separate from applied data

An easily observable model has three states:

- **Received candidate:** snapshot the config publisher wants the application to consider.
- **Validation outcome:** accepted, rejected, or ignored as stale/duplicate.
- **Active applied set:** the object business flows actually use.

```mermaid
flowchart TD
    A["Receive a complete candidate snapshot"] --> B["Parse and bind into a separate object"]
    B --> C{"Meets contract?"}
    C -->|No| D["Record rejection; retain active configuration"]
    C -->|Yes| E["Prepare dependent components if needed"]
    E --> F{"Usable?"}
    F -->|No| D
    F -->|Yes| G["Switch reference to new configuration"]
    G --> H["Confirm revision and effective behavior"]
```

The crucial point is never mutating the serving object while parsing or validating.

Do not follow a sequence of “set each field on the running bean, validate at the end, and try setting fields back if invalid.” Other readers may have already observed intermediate values, and side effects like opening new connections cannot be undone simply by reassigning fields.

### Why default refresh does not guarantee keeping the old good set

`ContextRefresher.refresh()` in the reference version updates `Environment` and then refreshes scope. It is not a transaction with an automatic step that restores all state if target or client recreation fails. See [ContextRefresher 5.1.0](https://github.com/spring-cloud/spring-cloud-commons/blob/v5.1.0/spring-cloud-context/src/main/java/org/springframework/cloud/context/refresh/ContextRefresher.java).

With `@RefreshScope`, the old target may already be destroyed while the new target is created only on next access. Validation or initialization can fail on that subsequent access. Do not infer that a successful refresh response proves every bean is already working with new data. Target mechanics are described in [Spring Cloud Context: Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

If preserving the previous good set is required, explicitly implement a validate-then-swap boundary, or use a rollout with separate snapshots.

## 4. Defining the contract for the example

Suppose the application has a property group:

| Property | Illustrative contract |
| --- | --- |
| `catalog.runtime.revision` | Non-blank release code matching lowercase letters/digits/dots/hyphens |
| `catalog.runtime.connect-timeout` | Between 1 ms and 2 s |
| `catalog.runtime.read-timeout` | Between 1 ms and 10 s |
| Relationship | Connect timeout does not exceed read timeout |

The relationship between the two timeouts is a **policy specific to this example**, not a universal constraint of every HTTP client or Spring.

The publisher also supplies a monotonically increasing sequence number called `generation`. This is release-workflow metadata, not a standard Spring Cloud Kubernetes property. It helps distinguish duplicate events from stale events.

An initial resource might look like:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-runtime-c42
  namespace: commerce-prod
  annotations:
    configuration.example/generation: "42"
data:
  catalog.runtime.revision: "cfg-42"
  catalog.runtime.connect-timeout: "500ms"
  catalog.runtime.read-timeout: "2s"
```

The adapter reading the resource must parse the generation annotation into a valid number and turn `data` into the input snapshot. The annotation name is a convention of the example; there is no automatic wiring from it into Java code.

All of the following cases should be tested:

| Candidate | What happens |
| --- | --- |
| Read timeout is `two-seconds` | Type conversion error |
| Missing read timeout | Required field error |
| Read timeout is `0ms` | Range validation error |
| Connect timeout `1500ms`, read timeout `1s` | Cross-field policy violation |
| Complete data, connect `500ms`, read `3s` | Passes example validation; behavior still needs verification |

Each candidate is a **complete snapshot** of the property group. Do not merge one new key with leftover keys from the previous round. If the system receives patches rather than snapshots, define rules to assemble a complete snapshot before validating.

## 5. Java example: bind separately, validate, then swap reference

The code below focuses on the configuration acceptance gate. It does not install a watcher, does not modify Spring `Environment`, and does not alter the default behavior of `/actuator/refresh`.

Intended call path:

```text
Adapter reads Kubernetes snapshot
        → RuntimeConfigGate.applyOrKeep(...)
        → Business flow calls RuntimeConfigGate.current()
```

The `catalog.runtime.*` group in this design must be consumed through the gate. Do not simultaneously auto-rebind the same group into other beans and assume everything is protected by the gate.

The example requires Spring Boot `Binder` and a Jakarta Validation provider, such as via the compatible validation starter. `Validator` is injected or provided by the application's validation infrastructure.

Place the following code in `RuntimeConfigGate.java`, adding your project package:

```java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

import jakarta.validation.Validator;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

import org.springframework.boot.context.properties.bind.BindException;
import org.springframework.boot.context.properties.bind.Bindable;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.context.properties.source.MapConfigurationPropertySource;

public final class RuntimeConfigGate {

    public enum Outcome {
        APPLIED,
        REJECTED_GENERATION,
        REJECTED_BINDING,
        REJECTED_VALIDATION,
        IGNORED_STALE
    }

    public record Candidate(
            @NotBlank
            @Pattern(regexp = "[a-z0-9][a-z0-9.-]{0,63}")
            String revision,
            @NotNull Duration connectTimeout,
            @NotNull Duration readTimeout) {

        @AssertTrue(message = "timeout-policy")
        public boolean isTimeoutPolicyValid() {
            if (connectTimeout == null || readTimeout == null) {
                return true;
            }

            return connectTimeout.compareTo(Duration.ofMillis(1)) >= 0
                    && connectTimeout.compareTo(Duration.ofSeconds(2)) <= 0
                    && readTimeout.compareTo(Duration.ofMillis(1)) >= 0
                    && readTimeout.compareTo(Duration.ofSeconds(10)) <= 0
                    && connectTimeout.compareTo(readTimeout) <= 0;
        }
    }

    public record Applied(long generation, Candidate settings) {
    }

    private final Validator validator;
    private final AtomicReference<Applied> active =
            new AtomicReference<>();

    private long highestSeenGeneration;

    public RuntimeConfigGate(Validator validator) {
        this.validator = validator;
    }

    public void initialize(
            long generation, Map<String, String> fullSnapshot) {

        if (applyOrKeep(generation, fullSnapshot) != Outcome.APPLIED) {
            throw new IllegalStateException(
                    "Initial runtime configuration is not valid");
        }
    }

    public synchronized Outcome applyOrKeep(
            long generation, Map<String, String> fullSnapshot) {

        if (generation <= 0) {
            return Outcome.REJECTED_GENERATION;
        }

        if (generation <= highestSeenGeneration) {
            return Outcome.IGNORED_STALE;
        }

        highestSeenGeneration = generation;

        Candidate candidate;
        try {
            var source = new MapConfigurationPropertySource(
                    Map.copyOf(fullSnapshot));
            var binder = new Binder(List.of(source));
            var result = binder.bind(
                    "catalog.runtime", Bindable.of(Candidate.class));

            if (!result.isBound()) {
                return Outcome.REJECTED_BINDING;
            }

            candidate = result.get();
        }
        catch (BindException ex) {
            return Outcome.REJECTED_BINDING;
        }

        if (!validator.validate(candidate).isEmpty()) {
            return Outcome.REJECTED_VALIDATION;
        }

        active.set(new Applied(generation, candidate));
        return Outcome.APPLIED;
    }

    public Applied current() {
        Applied applied = active.get();
        if (applied == null) {
            throw new IllegalStateException(
                    "No valid runtime configuration is active");
        }
        return applied;
    }
}
```

### What the example guarantees within its scope

`Binder` converts the snapshot into a new object. `MapConfigurationPropertySource` builds a binding source from the input map rather than pulling data directly from the live `Environment`. These two APIs are documented in [Binder](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/context/properties/bind/Binder.html) and [MapConfigurationPropertySource](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/context/properties/source/MapConfigurationPropertySource.html).

Calling `Binder` manually does not automatically run validation annotations. The code explicitly invokes `validator.validate(candidate)`; omitting this step would let a parseable duration string that violates bounds slip through. Spring documents `Validator` usage in [Java Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html).

There is only a single `active.set(...)`, after binding and validation both succeed. Rejection branches never touch the active object. `Candidate` and `Applied` are immutable records holding `String`, `Duration`, and `generation`; consumers receive no setters to mutate individual fields.

Business flows fetch the value set once per unit of work:

```java
RuntimeConfigGate.Applied applied = gate.current();
Duration connectTimeout = applied.settings().connectTimeout();
Duration readTimeout = applied.settings().readTimeout();
// Use the same applied instance for the entire decision in this unit of work.
```

Do not call `current()` again for individual keys if they must come from the same configuration bundle.

The record in this example is a candidate object freshly constructed via `Binder`. It is not a `@ConfigurationProperties` record expected to rebind via refresh scope.

### Boundaries to keep clear

- The input map must be non-null, contain no null keys or values, and be extracted by the adapter from a complete snapshot. Programming bugs or adapter bugs must not be swallowed as binding errors by a broad `catch (Exception)`.
- The code checks declared required keys, types, ranges, and relationships. It does not reject arbitrary unknown keys automatically; if your contract demands it, add an allowlist or an appropriate `BindHandler` to catch key typos as well.
- `initialize(...)` must be called once on the required startup path before the application is permitted to accept work. Instantiating the gate without calling `initialize` supplies no initial configuration.
- The gate manages only this data group. It does not create a transaction for the entire Spring `Environment` or all other beans.
- This code does not construct an HTTP client. If a client previously copied timeouts into a singleton, updating `active` will not update that client.
- If a client/pool must be replaced, prepare the entire new component before swapping the active reference and manage retiring the old resource afterward. Never close the old client before confirming the new candidate works.

Checks involving external service calls need their own timeouts and policies. Never hold the example's `synchronized` lock across a long network check; if adding asynchronous preparation, redesign coordination and re-check `generation` at commit time.

## 6. Duplicate events, out-of-order delivery, and rollback via new release

In the example, `generation` is assigned monotonically by the pipeline for this configuration stream. It is not wall-clock time and must not be inferred by parsing numbers from resource names or from `resourceVersion`.

`highestSeenGeneration` advances before inspecting content. Thus, once candidate 43 has been seen, the gate will not accept event 42 again, even if 43 was rejected. Fixing content must produce a new generation.

| Receipt order | Content | Outcome | Active set |
| --- | --- | --- | --- |
| 42 | `500ms` / `2s`, valid | `APPLIED` | 42 |
| 43 | Read timeout `two-seconds` | `REJECTED_BINDING` | Still 42 |
| 43 again | Fixed content reusing number 43 | `IGNORED_STALE` | Still 42 |
| 44 | Complete set `500ms` / `3s` | `APPLIED` | 44 |
| 42 arriving late | Old set | `IGNORED_STALE` | Still 44 |

Reusing a generation number for different contents breaks the example's release contract. Adapter and pipeline must agree on this rule.

To restore 42's values after 44 has been applied, publish a candidate 45 containing 42's good values and an explicit recovery revision. That publishes old values under a new sequence number, distinguishing an intentional rollback from a delayed event.

### This ordering exists only within one process

The gate does not persist `generation` or the active set to disk. After a process restarts, in-memory state is gone.

Never let a successful “kept the old good set” mask a dangerous situation: running Pods still hold 42, while the sole startup source has already been overwritten with bad 43. When a Pod restarts or autoscales, the new instance has no 42 left to retain.

If surviving restarts is required, retain a valid startup source with clear identity—such as a snapshot ConfigMap pinned by the Pod template. Keep new candidates separate from the stable snapshot until accepted by workflow checks.

Across multiple replicas, instances may be running different generations. A gate inside one JVM does not provide consensus or an atomic commit across the cluster. Orchestrators must inspect per-Pod outcomes before declaring an update complete.

## 7. When using standard refresh instead of a custom gate

Not every application needs to write a custom configuration acceptance gate. You can apply changes via rollout when configuration is critical or hard to swap at runtime.

If using ConfigMap `PropertySource` with Configuration Watcher and standard refresh, test the real failure behavior of your beans and version:

1. Does reloading the source read the right new data?
2. Does validation execute during rebind or when the new target is constructed?
3. Is the old bean still usable, or has its lifecycle ended?
4. Do consumers hold a proxy or an already-initialized copy/client?
5. After an error, can a subsequent refresh recover, or is a rollout required?

Configuration Watcher assists with notifications via HTTP or Spring Cloud Bus; it does not certify on the app's behalf that all property groups and clients accepted the new revision. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Never add a listener that merely logs an exception and claims “still using old config” if `Environment` or beans were actually partially mutated. Claims of preserving the old set must be backed by effective state and behavioral checks.

Similarly, never run a custom gate alongside an automatic update path for the same property group without defining which path owns the decision. Two parallel paths can leave part of the application using gate-accepted values while another part uses the candidate rejected by the gate.

## 8. Readiness and liveness must reflect two different questions

When a candidate is rejected, do not automatically equate “update failed” with “process needs to restart.”

| Actual state | Readiness per example policy | Liveness per example policy |
| --- | --- | --- |
| No valid required configuration yet | Do not accept work | Do not use liveness to substitute for startup validation |
| Candidate invalid, active set still valid and permitted | Can keep accepting work; report failure to adopt new version separately | Continue reflecting process health |
| Old set's permitted lifetime expired | Stop accepting affected work | Trigger restart only if restarting can genuinely aid recovery |
| Config left app unable to serve safely | Remove instance from serving traffic | Assess process recoverability; avoid useless restart loops |
| Creating new target failed; no working component remains | Stop accepting work needing that component | Do not pretend old set is active if old target is gone |

Kubernetes uses readiness to determine traffic eligibility in orchestration, whereas liveness failures can restart containers. Effects and thresholds of each probe are described in [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

If every Pod fails liveness merely because all received the same bad candidate, all Pods may restart together and fail startup on that same bad source. The result is losing even instances that could still serve safely with the previous good configuration.

### Separating serving health from update status

If the application provides a `HealthIndicator` named `runtimeConfig` reflecting **whether the currently active set is usable**, you can include it in readiness:

```yaml
management:
  endpoint:
    health:
      group:
        readiness:
          include: readinessState,runtimeConfig
```

This fragment is meaningful only after implementing an indicator with that exact name and policy. The gate code in Section 5 does not provide this indicator yet.

Information that “the latest candidate was rejected” can be exported separately via metrics, diagnostic endpoints, or alerts. Do not fold it into a single DOWN status and accidentally strip readiness from every Pod while they are still validly serving on the old set.

Spring Boot does not include every health indicator in the readiness/liveness groups by default. Check the health group and endpoint your probes actually call; see [Actuator: Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

If keeping the old set has a time limit, the indicator must enforce that expiration. “There is an object in `AtomicReference`” does not prove that object is permitted to serve forever.

## 9. Reporting enough error detail to fix without leaking data

A rejection record should state:

- Application, namespace, and Pod that received the candidate.
- Candidate generation/revision, if metadata was valid.
- Property group that failed.
- Failure stage: source read, binding, validation, client preparation, or apply.
- Fixed reason code and display-safe property name.
- Actual generation/revision still serving.
- Detection timestamp and owning team responsible for fixing it.

Example format emitted proactively by the application:

```text
event=runtime_config_rejected
candidateGeneration=43
activeGeneration=42
activeRevision=cfg-42
stage=binding
reason=INVALID_DURATION
property=catalog.runtime.read-timeout
```

This is not automatic output from Spring Cloud Kubernetes or from the gate class. Adapter and observability layers must implement appropriate reporting.

Never log raw snapshots, Secret contents, or full exceptions containing rejected values without controlling data masking. With Bean Validation, log the property path and constraint code rather than printing `getInvalidValue()`.

### Signals to distinguish

| Signal | Meaning |
| --- | --- |
| Candidate receipts count | Is the delivery pipeline active? |
| Successful applies count | How many candidates passed the acceptance gate? |
| Rejections count by stage/reason | Where are failures concentrated? |
| Skipped stale/duplicate events count | Quality and ordering of the event stream |
| Desired vs. active generation | Is there drift needing attention? |
| Time since drift began | How long has the old config been retained during this update? |
| Error rate and business latency | Does the accepted set produce expected behavior? |

Metric labels should have bounded cardinality, such as `result` and `reason`. Avoid turning every revision, Pod UID, or arbitrary error string into an unbounded label set; keep such details in logs or events.

Alerts should specify which candidate was rejected and which set the system is currently running. Merely alerting “refresh failed” leaves on-call engineers unsure whether serving remains safe or traffic must stop.

## 10. Recovery workflow by failure type

A practical response workflow can follow these steps.

### Step 1: halt further expansion

Stop distributing the same candidate to additional Pods or applications. Keep healthy instances running if they are still permitted to serve.

Do not repeatedly call refresh or restart all Pods before knowing which data is invalid. Doing so can wipe out good values still alive in running processes.

### Step 2: determine actual state

Compare desired data, running application version, loaded sources, effective values, and applied revisions per Pod.

Illustrative state-inspection commands:

```powershell
kubectl get pods -n commerce-prod -l app=orders-service
kubectl rollout status deployment/orders-service -n commerce-prod
kubectl rollout history deployment/orders-service -n commerce-prod
kubectl describe deployment orders-service -n commerce-prod
```

These commands are unexecuted illustrations. They inspect deployment state; to know the timeout actually in use, you still need evidence from the application and client.

### Step 3: choose the right fix

| Failure | Recovery path |
| --- | --- |
| Bad format or out of bounds | Publish a complete corrected snapshot under a new generation |
| Missing key | Add it to the snapshot per the version contract |
| Wrong source/namespace/read permissions | Fix the reference or permissions for the required identity and verb |
| Contract version mismatch | Restore a compatible app–config pair or publish a transitional set |
| Target/client broken after refresh | Restore a valid source and recreate via a supported mechanism; roll out if needed |
| Passed validation yet degraded behavior | Revert to a verified good set and investigate via canary |

Never open read access to all Secrets just to fix a ConfigMap read error. RBAC must match the exact needs of app clients and watchers; that is a delivery issue, not a timeout value fix.

### Step 4: fix the authoritative source of truth as well

If configuration is managed via GitOps or a pipeline, fix the authoritative source and create the recovery release there. A direct live patch can be overwritten back by the orchestrator if the source of truth still holds the invalid candidate.

When keeping snapshots by name, references in the Pod template must point to the verified set. Read permissions for the recovery snapshot must also still exist.

### Step 5: verify on a small scope

Apply to a single instance or small group. Verify:

1. Binding and validation outcomes.
2. Applied revision.
3. Bean/client usability.
4. Business behavior.
5. Readiness and rejection signals behaving properly.

An instance can pass Step 1 yet fail Step 3. An instance can pass all first three steps yet violate latency under load.

### Step 6: expand and close the incident

Expand only when criteria pass. Reconcile Pods still lagging in revision and clarify any cases permitted to stay on the old set.

Close the incident once the authoritative source is fixed, in-scope instances reach acceptable state, and a recovery configuration set remains ready if rollback is needed again.

### Limitations of Deployment rollback

`kubectl rollout undo` restores the Pod template according to Deployment revisions; it does not restore the historical contents of a mutable ConfigMap edited in place.

When a Deployment reports `ProgressDeadlineExceeded`, Kubernetes does not automatically roll back solely because of that status. A higher-level orchestrator must decide the action. See [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Therefore, do not write a plan saying “if config is bad, Kubernetes automatically rolls back.” Specify exactly who detects, who decides, and which image–configuration pair gets restored.

## 11. Testing failure branches before production use

Test suites must prove failure behavior, not just that valid candidates are accepted.

| Scenario | Outcome to verify |
| --- | --- |
| Startup receives valid set | Initializes effective set before accepting work |
| Startup receives invalid data | No instance becomes ready merely via an implicit fallback |
| Runtime receives wrong-type string | Rejects candidate; active set unchanged |
| Runtime lacks a required key | Does not implicitly merge leftover values from the prior set |
| Two timeouts violate cross-field rule | Rejected per declared contract |
| Unknown or misspelled key | Handled per chosen unknown-key policy; do not assume `Binder` checks all |
| Duplicate event delivered | Does not reapply the same generation |
| Stale event arrives after newer version | Does not regress effective configuration |
| Invalid candidate followed by valid fix | Recovers via a new generation |
| Concurrent reader during swap | Each unit of work uses one consistent snapshot |
| New client initialization fails | Does not break old good client in a pre-staging design |
| Pod restarts while desired source is invalid | Startup behavior matches the good-snapshot preservation plan |
| Different Pods receive different outcomes | Drift detectable per individual instance |
| Kubernetes API temporarily unreachable | Distinguishes source-read errors from validation errors; never applies empty data |
| Error messages involving Secrets | Never leaks values in logs, endpoints, or metrics |

These are recommended test scenarios to implement, not executed test results.

For the illustrative gate class, verify directly that the active `Applied` object remains the prior set after a rejection. For Kubernetes integration, also verify read sources, RBAC, adapter wiring, and real consumers.

Do not infer from a `Binder` unit test that Configuration Watcher delivered properly to every instance, or that a singleton client began using the new timeout.

## 12. Preserving the previous good set must be a provable policy

A design handling invalid candidates should answer these points:

- Where validity rules are defined and whether they execute on the apply path.
- What startup does when no usable set is available yet.
- Which set runtime keeps, and for how long.
- Which components might already be replaced or destroyed before the error is detected.
- How desired data is distinguished from actually serving data.
- How recovery works after restarts, delayed events, and while multiple versions run concurrently.
- What evidence shows consumers or clients use the accepted value set.

ConfigMaps, Secrets, and Configuration Watcher supply components of the delivery pipeline. `DiscoveryClient`, Spring Cloud LoadBalancer, and probes assist discovery, routing, and orchestration according to their functions. None of them decides on the application's behalf whether a new timeout, credential, or policy is valid.

Responding properly to invalid configuration starts with a clear boundary: **validate before turning a candidate into serving state; without that boundary, know what already changed and restore it through an explicit procedure**.
