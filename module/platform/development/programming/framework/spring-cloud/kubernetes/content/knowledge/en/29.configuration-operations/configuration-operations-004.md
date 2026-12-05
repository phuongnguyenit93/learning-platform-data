# Releasing Configuration Changes Compatible with Application Versions

A ConfigMap that is valid YAML can still break an application if it changes key names, time units, or the meaning of a value that running code does not yet understand. During a rolling update, multiple application versions coexist, so configuration must be compatible with each Pod generation as well as the rollback path.

In the **Configuration Operations** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson teaches how to release configuration as part of the deployment contract. The scope covers ConfigMaps, Secrets, refresh via Configuration Watcher, Pod health tracking, and the impact of DiscoveryClient/Spring Cloud LoadBalancer when multiple versions serve concurrently.

After this lesson, you will be able to:

- Distinguish between application version, configuration schema, and content revision.
- Build a compatibility matrix for permitted application–configuration pairs.
- Rename or remove keys through an expand-and-contract workflow.
- Pin a specific configuration version to a Pod template for reproducible releases.
- Choose rolling update or in-place refresh depending on the type of change.
- Canary, observe, and roll back without creating untested version pairs.

Examples use hypothetical versions of `order-service`. Contracts, revision names, and compatibility rules in this lesson are illustrative application designs, not default schemas provided by Spring Cloud Kubernetes. Spring Boot references the 3.5 branch; Watcher mechanics reference Spring Cloud Kubernetes 3.3.

## 1. Configuration Is Also an Interface Between Releasers and Running Code

Suppose version A1 reads:

```yaml
order:
  remote:
    timeout-ms: 800
```

A2 switches to a clearer name:

```yaml
order:
  remote:
    request-deadline-ms: 800
```

If `timeout-ms` is immediately deleted from a shared source, A1 Pods may lack configuration, fall back to unexpected defaults, or fail on refresh. If A2 is deployed first and requires the new key, A2 Pods may fail to start with the existing configuration.

Even when key names stay identical, changing `800` from milliseconds to seconds is a contract-breaking change. Changes that require review include:

| Change | What must be verified |
|---|---|
| Adding a key | Do old versions ignore or reject unknown keys? |
| Renaming or removing a key | Do old readers still require that key? |
| Changing data type | Do both the binder and consuming code accept it? |
| Changing units | Does the value still carry the same meaning? |
| Changing defaults | When the key is absent, do old and new behaviors differ? |
| Adding enum values | Do old readers understand the new value? |
| Enabling a feature | Do all required instances and dependencies already support it? |
| Rotating credentials or certificates | Do both the application and receiving system still accept them? |

Compatibility must be evaluated behaviorally. "The application starts" does not prove it handles requests correctly.

## 2. Distinguishing Three Types of Versions

| Identifier type | Example | Question answered |
|---|---|---|
| Application version | A1, A2, or image digest | Which codebase is running? |
| Configuration schema | 1, 2 | Which contract defines the structure and semantics? |
| Configuration revision | c10, c11, c20 | Which concrete content snapshot is this? |

Two revisions sharing the same schema can still alter behavior drastically, such as raising concurrency from 10 to 1,000. Thus, an identical schema does not imply a low-risk change.

Conversely, one application version can support multiple schemas if it has the corresponding readers and normalization step. Do not infer schema by slicing part of an application version or comparing ConfigMap name strings.

A release should be recorded with this metadata bundle:

```text
release-id
image or image digest
config reference
config schema
config revision
secret/version reference if any
profiles and allowed overrides
compatibility conditions with dependencies or external data
```

This is release management metadata, not a place to store Secret payloads. A configuration requiring multiple sources must record the complete set of sources forming the desired snapshot.

## 3. Building a Compatibility Matrix Before Ordering Releases

In this example, the rules are:

- A1 understands only schema 1, reads `timeout-ms`, and accepts verified extra keys.
- A2 understands schemas 1 and 2, with a normalization step for old/new names.
- C10 uses schema 1, containing only the old name.
- C11 uses schema 1, containing both names with identical values, new feature still off.
- C20 uses schema 2, containing only the new name, new feature still off.
- C21 uses schema 2, enabling the new feature after system prerequisites are met.

Expected matrix:

| Application | C10: old name | C11: both names, same value | C20: new name only | C21: new feature enabled |
|---|---|---|---|---|
| A1 | Allowed | Allowed per verified contract | Rejected | Rejected |
| A2 | Allowed via compatible reader | Allowed | Allowed | Only when dependencies/protocols are ready |

"Allowed" in the table must be proven by testing binding, validation, and related behavior. It is not an automatic conclusion from an annotation.

`@ConfigurationProperties` has an `ignoreUnknownFields` option; the Spring Boot API describes ignoring unknown fields. See [ConfigurationProperties](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/context/properties/ConfigurationProperties.html). However, an application may use a strict binder, a custom schema, `@Value`, or other validation code.

If A1 rejects new keys, you cannot use the "add new key to shared source" step from the example. In that case, deploy a compatible reader first or separate configuration sources by application generation.

The matrix must also include versions that could still return: running Pods, Jobs/CronJobs, standby workloads, rollback versions, and Pods created by an autoscaler during transition.

## 4. Using Expand and Contract to Change Contracts

An illustrative transition path:

```mermaid
flowchart LR
    A[A1 + C10] --> B[A1 + C11]
    B --> C[A1 and A2 co-serving with transitional config]
    C --> D[A2 + C11]
    D --> E[A2 + C20]
    E --> F[A2 + C21 if prerequisites met]
```

### 4.1. Expand: Add New Capabilities While Keeping the Old Contract

C11:

```yaml
order:
  contract:
    schema-version: 1
    revision: c11
  remote:
    timeout-ms: 800
    request-deadline-ms: 800
  features:
    new-checkout: false
```

Both names here share the same meaning of overall call budget in milliseconds. Never use one name as a read timeout and the other as a total deadline and call them compatible aliases.

A1 continues reading `timeout-ms`. A2 uses the new name if present, while still supporting C10. If both keys appear with different values, the example rule rejects rather than silently picking one name.

Keep both values consistent via pipeline checks and the A2 reader. Do not rely on operators remembering to update two places manually without validation.

### 4.2. Switch Readers: Deploy A2 While Both Generations Co-Serve

During this phase, keep the new feature disabled and preserve old behavior. Focus on confirming A2 reads the transitional configuration properly while A1 Pods continue serving normally.

If using versioned ConfigMaps, A1 Pods can remain attached to C10 while A2 Pods attach to C11. What matters is that both snapshots behave compatibly during the overlap; it is not mandatory for every Pod to always read the exact same ConfigMap name.

If using a shared mutable-in-place source, every reader using that source must accept C11 before it is published. A watcher may deliver changes to multiple Pods faster than expected, so do not consider only the newly deployed Pods.

### 4.3. Contract: Remove the Old Name When No Readers Need It

C20:

```yaml
order:
  contract:
    schema-version: 2
    revision: c20
  remote:
    request-deadline-ms: 800
  features:
    new-checkout: false
```

Move to C20 only after confirming:

- No instances on the relevant serving path still need the old key.
- Jobs, autoscaling, and standby workloads will not recreate old readers with incompatible sources.
- The rollback procedure knows to return to a verified A1+C10 or A1+C11 pair.
- Configurations and credentials needed for rollback remain usable.

Do not delete the old key merely because the Deployment reports enough new replicas. Inspect all consumers of the source and the release policy.

### 4.4. Enabling New Behavior Is a Separate Change

C21 may only flip `new-checkout` to `true`, yet its business impact still requires independent evaluation.

A feature flag does not conjure missing code in A1. Nor does it guarantee downstream APIs or data schemas already support the new behavior. When enabling a flag, check producers, consumers, data formats, and the rollback path.

If rolling out by user group or tenant, a consistent routing rule is required. Letting each Pod decide randomly can cause a single workflow to hit two incompatible behaviors.

## 5. Validating the Contract and Normalizing Configuration in the Application

### 5.1. Validate Metadata at Startup

Example with Spring Boot 3.5, Java 17, and Bean Validation:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(
        prefix = "order.contract",
        ignoreUnknownFields = false)
@Validated
public record ConfigContract(
        @NotNull @Min(1) @Max(2) Integer schemaVersion,
        @NotBlank
        @Pattern(regexp = "[a-z0-9][a-z0-9.-]{0,63}")
        String revision) {
}
```

Register with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(ConfigContract.class)` and include a suitable Bean Validation implementation, typically via the validation starter.

This sample validates metadata for A2. A1 must enforce schema limits per its own contract. Do not put `@Max(2)` on every image and assume A1 already understands schema 2.

Spring Boot supports validation with `@ConfigurationProperties` and `@Validated`; see [Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html). The record above illustrates startup binding/validation and does not promise safe automatic replacement solely via a refresh.

### 5.2. Normalize Old and New Names into One Internal Model

**Pseudocode for the A2 reader:**

```text
read schema and revision
if schema is not in {1, 2}:
    reject

if schema = 1:
    require timeout-ms to exist
    if request-deadline-ms exists and differs from timeout-ms:
        reject due to conflicting aliases
    effectiveDeadlineMs =
        request-deadline-ms if present, otherwise timeout-ms

if schema = 2:
    require request-deadline-ms to exist
    reject timeout-ms because this schema removed the old name
    effectiveDeadlineMs = request-deadline-ms

require effectiveDeadlineMs in range 50..10000
check other business relationships
build internal snapshot with a single normalized deadline field
```

The 50..10000 ms range is merely an illustrative bound for the hypothetical application. Check data types, nulls, and units before comparing.

After normalization, service callers use a single model. Never let individual beans pick aliases in differing orders.

If a snapshot is invalid at startup, the application must not report ready to serve with that configuration. If using refresh, design snapshot preparation and publication separately, retaining the last known good state when business logic allows. A single framework rebind does not guarantee an atomic transaction across all beans and resources.

## 6. Choosing an Application Strategy by Change Type

| Change type | Usually easiest-to-control approach |
|---|---|
| Small parameters with a safe refresh contract | Scoped refresh with explicit validation |
| Structural/schema changes or resource lifecycles | Versioned configuration and Pod replacement |
| Parameters read only at startup | Roll out new Pods |
| Credential changes needing overlap | Coordinated rotation plan with authentication backend |
| Changes needed only at release time | Configuration Watcher may be unnecessary |

For environment variables, running processes do not automatically pick up new ConfigMap values. ConfigMap volumes have different update mechanics; `subPath` mounts do not receive automatic updates the same way. See [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Reading a changed file and applying it to running objects are two separate concerns. Spring Boot does not automatically turn every mounted file into a dynamic configuration source with validation and rollback.

Do not choose refresh solely because it avoids creating new Pods. Real costs may hide in pools, caches, clients, or initialization side effects.

## 7. Pinning Versioned Configuration to the Pod Template

### 7.1. Create One ConfigMap per Snapshot

**Illustrative manifest for C11:**

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-config-c11
  namespace: release-lab
immutable: true
data:
  application.yaml: |
    order:
      contract:
        schema-version: 1
        revision: c11
      remote:
        timeout-ms: 800
        request-deadline-ms: 800
      features:
        new-checkout: false
```

When content changes, create a new name like `order-config-c20`. Never delete and recreate the same old name with a different payload, as that breaks the meaning of "this name is this snapshot."

`immutable: true` prevents modifying the data of an existing ConfigMap; it does not stop authorized users from deleting the resource. RBAC and retention policies must still protect artifacts in use or needed for rollback.

### 7.2. Update Image and Configuration Reference in the Same Pod Template

Deployment example for the A2+C11 pair:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: release-lab
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
      annotations:
        example.com/release-id: a2-c11
        example.com/config-revision: c11
    spec:
      containers:
        - name: order-service
          image: registry.example.com/order-service:2.0.0
          env:
            - name: SPRING_CONFIG_IMPORT
              value: file:/etc/order-config/application.yaml
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
          ports:
            - name: http
              containerPort: 8080
          volumeMounts:
            - name: application-config
              mountPath: /etc/order-config
              readOnly: true
          startupProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
      volumes:
        - name: application-config
          configMap:
            name: order-config-c11
```

The image and registry in the example are placeholders. Use an image actually implementing the A2 contract and corresponding Actuator setup; in reproducible releases, pin by digest or enforce an immutable tag policy.

The example chooses file reading via `SPRING_CONFIG_IMPORT` and omits `optional:` for the required file. The image must be configured so it does not simultaneously import an unintended Kubernetes API source. Mounting a file does not require the application to call the API just to read that file.

Health paths and probe access permissions are assumptions that must be configured in the image. Ensure readiness succeeds only after required validation; never expose Secrets or full payloads via health endpoints.

Changing the ConfigMap reference in the Pod template triggers a rollout. Editing a ConfigMap while keeping its name unchanged does not automatically create a new Deployment revision. See [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Changing both the image and config reference in the same template binds the two choices for new Pods. It does not create an atomic transaction across the ConfigMap, Secret, and all related Kubernetes objects. Prepare sources first, verify they exist, and then update the template.

### 7.3. Account for Pods Created Later

Pinning sources ensures Pods created by HPA, restarts, or node replacement read the template's exact snapshot. If the template still points to a shared mutable name, new Pods can receive different content than running Pods despite identical image and ReplicaSet.

If using a checksum annotation to trigger rollout, the checksum must be computed from the desired content under a consistent rule and placed in `spec.template.metadata`. However, a checksum does not preserve the old payload of a mutable source and does not solve rolling back that source.

When multiple ConfigMaps/Secrets exist, record the full set of references in the release. Kubernetes does not automatically guarantee an atomic business snapshot across multiple independently edited resources.

## 8. Organizing Releases Around Explicit Control Gates

### 8.1. Before Entering the Cluster

Verify:

1. Configuration has valid types, units, and satisfies relational constraints.
2. Target image can read the new configuration.
3. Versions that may still run during transition can read their corresponding sources.
4. Feature flags remain in a safe state for the current phase.
5. No unexpected overrides exist from environment variables, command line, or profiles.
6. Rollback pair and sources to retain have been identified.

Spring Boot merges multiple property sources in precedence order. Content inside a ConfigMap file may not be the final effective value if a higher-priority source overrides it.

For example, the revision may still report `c11` while an old environment variable overrides the deadline to another value. Therefore, revision observation must accompany effective configuration validation and checks on permitted overrides.

### 8.2. Canary Before Shifting All Traffic

You can create a separate canary workload with the A2+C11 pair and a dedicated test traffic path. Focus checks on:

- Startup, readiness, and binding/validation errors.
- Actual request behavior using post-normalization values.
- Latency, timeouts, retries, and downstream dependency impact.
- Behavior when the canary Pod is recreated.
- Ability to return to the previous pair.

A Kubernetes Service whose selector matches both stable and canary does not automatically provide fixed per-version traffic percentages. If controlled traffic splitting is needed, use a routing mechanism that genuinely supports it or separate Services and test paths.

Similarly, both generations appearing in DiscoveryClient does not prove Spring Cloud LoadBalancer has isolated the canary. Verify instance filters, metadata, and actual target-selection policies.

### 8.3. Expand Rollout with Stop Conditions

Define stop conditions upfront, such as:

```text
Contract/schema error occurs: halt the new batch immediately
Any Pod reports wrong revision after convergence deadline: halt and investigate
Error rate or p99 exceeds agreed threshold: halt expansion
Incompatible credentials/dependencies: do not advance to next step
```

Thresholds must be based on the environment and measured traffic. A configuration that only passes startup checks can still fail on rarely exercised request paths.

`maxUnavailable` and `maxSurge` pace the rollout; they do not validate configuration contents. `progressDeadlineSeconds` detects lack of progress per Deployment mechanics; it does not replace business acceptance gates or auto-roll back on arbitrary errors.

## 9. Controlling Watcher When Multiple Versions Coexist

Configuration Watcher can broadcast notifications to multiple application instances over HTTP or Spring Cloud Bus. Documentation for [Configuration Watcher 3.3 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html) describes this mechanism.

Watcher does not inherently know that A1 only accepts schema 1 while A2 understands schema 2. Sharing an application name or appearing together in discovery is not proof of compatibility.

Before editing a watched source, clarify:

| Question | Consequence to avoid |
|---|---|
| Which generations read this source? | Refreshing a new schema into an old reader |
| Which instance set receives the fan-out notification? | Stable receiving changes meant only for canary |
| Does the app read via API, file, or environment variables? | Receiving notifications while actual values do not change |
| If validation fails, which state remains active? | Some beans updated while others remain old |
| How are duplicate retries/refreshes handled? | Recreating resources repeatedly or recording wrong revisions |

Do not treat object-selection labels as if they were a schema negotiation system. If configuration must be isolated by generation, design separate sources and target sets, with appropriate access permissions and application/service names.

For contract-breaking changes, versioned configuration and rollouts are usually easier to control than broadcasting a wide refresh. If in-place changes are unnecessary, do not deploy Watcher simply because the app runs on Kubernetes.

## 10. Rolling Back the Right Application–Configuration Pair

### 10.1. Choose the Rollback Target Before Executing

Suppose the current state is A2+C20 and A1 cannot read C20.

| Intended target | Assessment |
|---|---|
| A1+C20 | Invalid according to matrix |
| A1+C11 | Valid if artifacts and dependencies remain compatible |
| A1+C10 | Valid if that pair was verified |
| A2+C11 | Can be used to revert configuration while keeping new code |

Rolling back only the image can produce an untested pair. With a shared mutable source, reverting to an old image does not automatically revert to the old configuration payload.

A Deployment revision stores the Pod template, not copies of the contents of every ConfigMap/Secret that template referenced. If the ConfigMap name stays the same while its data changed, `kubectl rollout undo` does not automatically restore that payload.

If the old Pod template pinned a versioned configuration name and the artifact remains intact, reverting to that template can restore the intended reference. You must still verify credentials, data, and external dependencies.

### 10.2. Rollback Order Depends on Source Strategy

With versioned sources:

1. Verify the target pair's image and source set still exist.
2. Verify compatibility with current dependency state.
3. Update the Pod template to the chosen image and references.
4. Observe startup, applied revision, and business behavior.
5. Preserve artifacts for investigation and do not clean up sources still in use.

With a shared mutable source, add a plan to return contents to a state accepted by every running reader. Avoid restoring a payload only A1 understands while A2 no longer supports it.

If GitOps or another controller manages desired state, changes must be reflected in the corresponding control source. Manual edits in the cluster can be reconciled back to the failing configuration.

### 10.3. Credentials and Data Can Constrain Rollback

An old Secret revision may no longer be valid at the downstream system. If credentials were revoked, pointing Pods back to the old reference will not restore access.

During planned key or credential rotations, an overlap window is typically needed: the receiver accepts both during transition, workloads switch to the new value, convergence is confirmed, and only then is the old value revoked. During a secret leak incident, emergency revocation policies may forbid that overlap window.

Similarly, an old application may not understand data written by a new feature. Disabling a feature flag does not delete or reverse-migrate data. Configuration release plans must identify changes with hard-to-reverse effects.

## 11. Observing Desired vs. Applied Versions

An annotation in a Pod template expresses deployment intent. It does not prove the application read the right source, passed validation, and published that snapshot.

Emit a safe signal from the application:

```text
app_release=A2
config_schema=1
config_revision=c11
config_apply_result=APPLIED
instance=<identifier suitable for observability system>
```

The field names above are custom instrumentation suggestions, not default metrics from Spring Cloud Kubernetes.

Never log Secret payloads or direct secret hashes merely to prove a revision. Use non-sensitive version IDs; keep details in logs/traces or internal endpoints with proper authorization.

Separate two observation groups:

| Group | Contents |
|---|---|
| Technical | Bind/validation, startup, Ready, apply failures, duration, converged instance count |
| Behavioral | Error rate, latency, timeouts/retries, business outcomes, and dependency impact |

Unboundedly incrementing revisions should not automatically become metric labels on every time series. Use logs/traces for correlation and aggregate metrics by bounded release generation.

A single request through a Service returning the right value reflects only the instance that handled that request. To confirm convergence, observe the full target instance set or reliable aggregated data from them.

## 12. Hands-On Contract Transition and Rollback Practice

Practice in a test namespace with non-sensitive data. Prepare real A1/A2 images following the example contract, Actuator/probes, and a safe deadline-behavior test path. YAML snippets are templates for learners, not assertions that the environment or images already exist.

### 12.1. Prepare and Verify Artifacts

Create C10, C11, C20, and C21 with distinct names, content-matched revisions, and immutability policies. Save release manifests binding images to config references.

Test the matrix:

| Pair | Test expectation |
|---|---|
| A1+C10 | Starts and preserves old behavior |
| A1+C11 | Starts, ignores extension per contract |
| A1+C20 | Rejected due to unsupported schema |
| A2+C10 | Normalizes from old name |
| A2+C11 | Both names consistent, equivalent behavior |
| A2+C20 | Accepts new name without old name |
| A2+C11 with two differing values | Rejects conflicting aliases |

Also test wrong key types, out-of-range schemas, missing revisions, and an unexpected environment override. The goal is testing effective configuration with real readers, not merely parsing standalone YAML.

### 12.2. Traverse the Dual-Version Coexistence Phase

Start from A1+C10. Roll out transitional configuration per the chosen strategy, then create an A2+C11 canary.

While both A1 and A2 serve concurrently, confirm:

- No instance reads a schema beyond its capability.
- Effective post-normalization value remains 800 ms per the example.
- New feature stays disabled.
- Canary routing stays within scope.
- Recreated A2 Pods still read C11, not a different mutable source.

Expand A2 only after conditions pass. Do not enable the new feature in the same step if the current goal is proving reader compatibility.

### 12.3. Contract and Practice Intentional Rollback

Once no old readers remain in the relevant scope, move A2 to C20. Keep C10/C11 per retention policy.

Practice rolling back to A1+C11 using the prepared target release manifest. Do not merely swap the image back to A1 while keeping C20.

If using GitOps, revert desired state through the environment's workflow. Verify the controller does not push the workload back to the wrong pair after a reconciliation interval.

### 12.4. Collect Operational Evidence

Bash example for practitioners:

```bash
kubectl -n release-lab get deployment order-service -o yaml
kubectl -n release-lab get pods -l app=order-service -o wide
kubectl -n release-lab rollout status deployment/order-service --timeout=300s
kubectl -n release-lab rollout history deployment/order-service
kubectl -n release-lab logs <pod-name> -c order-service --since=10m --timestamps
```

Reconcile images, volume references, Pod templates, and revision signals from the application. Restrict shared outputs if manifests/logs contain internal metadata.

Timeouts on watch commands only bound the wait command session; they do not automatically revert or halt a release. Ready status and rollout completion must also be paired with behavioral test results.

## 13. Operational Anti-Patterns to Recognize

| Practice | Risk | Corrective action |
|---|---|---|
| Deleting old keys as soon as new keys are added | Old readers fail during rolling update | Use a transition phase or separate sources |
| Assuming new keys are always ignored | Old binders/schemas may reject them | Verify with old reader images |
| Giving two aliases different values | Each generation exhibits different behavior | Validate consistency and normalize |
| Using the same ConfigMap name for all payloads | Hard to reproduce and roll back | Manage snapshots with immutable names/revisions |
| Rolling back only the image | Creates invalid image–config pairs | Revert to a verified pair |
| Checking only currently running Pods | New HPA Pods receive different content | Pin sources in template and test Pod recreation |
| Enabling flags alongside deploying new readers | Hard to isolate causes, risk of protocol mismatch | Separate reader migration from enabling behavior |
| Broadcasting Watcher widely during schema changes | Old readers receive incompatible refreshes | Identify consumers and isolate target scopes |
| Deleting old sources right after rollout finishes | Loses rollback path or breaks other workloads | Clean up by reference tracking and retention windows |
| Observing only the revision annotation | Intent differs from applied configuration | Observe from inside the application and verify behavior |

Reliable configuration releases depend on preserving the link between application code, schemas, content snapshots, and external conditions. Every transition step needs a permitted version pair, convergence evidence, and an available rollback target.
