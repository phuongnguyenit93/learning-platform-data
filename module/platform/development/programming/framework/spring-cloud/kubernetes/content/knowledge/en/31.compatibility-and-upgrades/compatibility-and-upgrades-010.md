# Phased Upgrade Plan and Rollback Criteria

In the **Compatibility and Upgrades** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson guides you through planning an upgrade of a Spring system running on Kubernetes in small scopes, measuring outcomes, and deciding when to roll back to a known-good state.

The scope covers the Spring Boot/Spring Cloud/Spring Cloud Kubernetes version set, Kubernetes client, `DiscoveryClient`, ConfigMap, Secret, Spring Cloud LoadBalancer, Configuration Watcher, RBAC, and Pod health. Include only the features the application actually uses.

After this lesson, you will be able to:

- Choose an upgrade unit small enough while still keeping a compatible dependency set.
- Prepare baseline state and artifacts required for recovery.
- Design testing, canary, and expansion phases with measurable criteria.
- Distinguish rolling back an image from restoring the entire deployment state.
- Define rollback criteria, halt criteria, and cases requiring a forward fix instead of running the old image.

## 1. Phased Upgrades Mean Partitioning Deployment Scope

A common mistake is interpreting "phased" as upgrading one library at a time: bumping Spring Boot first, keeping an incompatible Spring Cloud, and trying to force the application to boot. A better partitioning is:

> Within one application, replace a verified compatible version set; across a system, deploy that set sequentially to each application group or traffic slice.

The unit of change can be:

| Unit | Example | What must remain valid |
| --- | --- | --- |
| One application | Upgrade `catalog-api` ahead of other services | In-process dependencies are compatible |
| One instance group | Separate canary Deployment | Routing and observability distinguish both groups |
| One feature group | Switch config loading path after runtime baseline stabilizes | Dedicated verification exists for the behavior change |
| One controller | Upgrade Configuration Watcher | Compatible with all applications the controller still manages |

Spring Boot and Spring Cloud sets must be cross-checked against official sources at preparation time: [Spring Cloud](https://spring.io/projects/spring-cloud/) and [Spring project generations](https://spring.io/projects/generations/). Do not use matching major numbers to infer project compatibility.

This lesson uses **V0** for the known-good running application image, **V1** for the candidate image, **R17/R18** for configuration revisions, and **W0/W1** for the old/new controller. These are planning labels, not product version numbers or recommendations to choose a specific release.

## 2. Document Current State Before Scheduling the Upgrade

### 2.1. Record the Running Deployment Set

The record must reflect actual Pod state, not merely a build file or manifest in Git.

| Component | Information to save |
| --- | --- |
| Application | Commit, release ID, image digest, and replica count |
| Runtime/dependencies | Java, Spring Boot, Spring Cloud BOM, and actually resolved versions |
| Kubernetes client | Client type and discovery API in use |
| Configuration | Loading source, namespace, ConfigMap/Secret names, revision, and profiles |
| Permissions | ServiceAccount, Role/RoleBinding, and namespace scope |
| Discovery/LoadBalancer | Service, port, instance selection rules, and unready instance handling |
| Watcher | Image, watched sources, app mappings, HTTP/Bus, and refresh strategy |
| Operations | Probes, resources, HPA, quotas, deployment mechanism, and startup time |
| Related data | Active API contracts, messages, cache/schemas, and valid credentials |

Record Secret references or versions in your secret management system; do not copy Secret values into upgrade logs, runbooks, or dashboards.

Old images must still be pullable from the registry. Recording digests identifies exact image content instead of relying on a mutable tag that might be reassigned. See [Kubernetes image tag and digest rules](https://kubernetes.io/docs/concepts/containers/images/).

### 2.2. Select the Exact Features Requiring Verification

| Feature in use | Required verification |
| --- | --- |
| `DiscoveryClient` | Finds the right Service/namespace, right port, and right instances |
| ConfigMap via API | Reads using the real ServiceAccount, right name/profile, and effective values |
| ConfigMap via volume | File mounts properly; Spring reads the right path at the right time |
| Secrets | Reads the right source and connects successfully to target systems |
| Spring Cloud LoadBalancer | Requests reach the right instance pool, handling departing instances |
| Configuration Watcher | Source changes affect only target apps; each Pod converges to the new revision |
| Only Service DNS and mounted files | Verify that path; do not add `DiscoveryClient` or Watcher unnecessarily |

`DiscoveryClient` has namespace options and instance-list criteria that must be checked against your version. See [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Do not turn an upgrade into an occasion to turn on every Spring Cloud Kubernetes feature. Every added feature increases permissions, network paths, and state that must be restored on rollback.

### 2.3. State Explicitly What Stays Constant in Each Phase

Example scope for an initial step:

```text
Goal: replace the dependency/runtime set in image V1.
Business configuration: keep R17.
Kubernetes client: keep the currently used family.
Configuration loading path: keep the current mechanism.
Discovery and LoadBalancer: keep Service/namespace scope.
Watcher: keep W0 and current notification scope.
Business data: do not delete or change semantics of old fields yet.
```

This helps isolate causes when outcomes diverge. If changes must move together, record them as a single combined deployment and recovery unit.

## 3. Prepare Compatibility Matrix and Restorable State

### 3.1. Test by Combination, Not Only by Individual Component

| Combination | Role | Pre-deployment condition |
| --- | --- | --- |
| V0 + R17 + W0 | Baseline state | Currently backed by healthy operational evidence |
| V1 + R17 + W0 | Image upgrade step | Must be verified if this is the first step |
| V1 + R18 + W0 | Configuration change step | Separately test the impact of R18 |
| V0 + R18 + W0 | Old image meeting new config | Treat as a rollback path only if verified |
| V0/V1 + W1 | Phase where apps share new controller | W1 must work properly with both coexisting groups |

Illustrative deployment path:

```mermaid
flowchart LR
    A["V0 + R17: baseline state"] --> B["V1 + R17: upgrade image"]
    B --> C["V1 + R18: update config afterward"]
    B -->|if criteria fail| A
    C -->|restore image and config| A
```

Rolling back from V1 + R18 to V0 + R17 requires restoring **both** components if V0 cannot accept R18. Reverting only the image to V0 does not return the system to baseline.

### 3.2. Build Compatibility Is the First Gate, Not the Final Gate

Spring Cloud provides a compatibility verifier to catch certain incompatible Spring Boot combinations. Disabling the verifier does not make an invalid pair compatible; nor does this check cover all Kubernetes behaviors. See [Spring Cloud Compatibility Verification](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html#spring-cloud-compatibility-verification).

Distinguish four levels:

1. Dependencies resolve and the application can start.
2. Kubernetes integrations work with expected permissions and configuration.
3. The new version coexists with the old version across APIs/messages/data.
4. The old state remains recoverable after the applied changes.

An upgrade failing level 3 or 4 lacks a safe rollback path even with a green build.

### 3.3. Prepare a Recovery Reference Set

```yaml
releaseId: catalog-before-upgrade
application:
  imageDigest: "VERIFIED_V0_DIGEST"
  configRef: catalog-config-r17
  secretVersionRef: "STILL_VALID_CREDENTIAL_VERSION"
  serviceAccount: catalog-runtime
  deploymentRevision: 12
platform:
  watcherRelease: "VERIFIED_W0"
  routingRevision: "ROUTING_STABLE"
  rbacRevision: "V0_COMPATIBLE_RBAC"
```

This is a documentation template, not a Kubernetes resource for `kubectl apply`. Placeholders must be filled with evidence from your deployment environment; revision 12 is illustrative only.

Retain ConfigMaps/Secrets and required references throughout the entire window in which rollback remains permitted. Resource-cleanup policies must not delete them as soon as V1 starts running.

## 4. Design Phases and Promotion Gates

| Phase | Scope | Verification content | Promotion gate |
| --- | --- | --- | --- |
| Preparation | Production untouched | Version set, images, configs, and recovery paths | Artifacts ready and owners assigned |
| Test environment | Representative replica | Startup, permissions, config, discovery, and business logic | Required checks pass; rollback rehearsed |
| Canary | Explicitly routed group | V1 behavior with representative data and traffic | Thresholds met with sufficient samples/window |
| First expansion | One app group or traffic slice | Impact on downstreams, API server, and controllers | No regressions exceeding criteria |
| Further expansion | Remaining groups | Cross-replica consistency and load capacity | Sufficient capacity and recovery path intact |
| Stabilization | Full upgraded scope | Periodic jobs, refreshes, reconnects, and peak load | Defined observation window completes |
| Cleanup | After rollback window closes | Unused permissions, old sources, artifacts, and configs | Explicit sign-off on the new baseline state |

Percentages such as 5% → 25% → 100% can be used in a plan, provided routing supports them and measurements confirm actual traffic ratios. Dividing canary replicas by total replicas does not guarantee exact request shares, especially with long-lived connections, sticky sessions, or uneven traffic.

For low-traffic applications, extend the observation window or generate representative synthetic traffic. If the timer expires without enough samples, hold at the gate rather than auto-marking pass.

### 4.1. Ordering Image, Client, and Configuration Mechanism Upgrades

A sequence that is typically easy to verify:

1. Lock down the compatible version set and build image V1.
2. Verify V1 against existing configuration and deployment style.
3. Expand V1 by group while keeping configuration data at R17.
4. Once stable, change individual mechanisms if needed: Config Data loading, client type, or discovery path.
5. Perform Watcher/reload changes in a scoped step with its own rollback path.
6. Narrow permissions and remove temporary compatibility bridges once the rollback window ends.

This is not a mandatory sequence for every system. If the legacy controller does not support V1, prepare a separate controller/scope or a verified bridge step first.

When migrating bootstrap to Config Data, do not enable both mechanisms simultaneously to try keeping both loading paths. This rule is stated in [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html). Also verify winning sources and effective values after switching.

## 5. Set Halt and Rollback Criteria Before Deploying

An actionable criterion must specify **measurement scope, metric, threshold, time window, sample size, and action**.

The numbers below are examples for a hypothetical API. In real use, replace them with your system's accepted SLOs, load levels, error budgets, and recovery times.

| Signal | Example criterion | Defined action |
| --- | --- | --- |
| Critical business error | A transaction produces wrong effects or risks data integrity | Halt expansion, block the failing path, and handle incident immediately |
| Watcher scope error | A refresh/shutdown hits outside the permitted group | Stop notifications to wrong scope and restore right routing/controller |
| Canary request errors | Error rate > 1% over a 5-minute window with at least 1,000 valid requests | Roll back if linked to the change and no recovery blocker exists |
| Canary latency | p95 > 250 ms **and** > 1.25x the stable group for the same request type over 5 minutes | Hold or roll back according to agreed impact severity |
| Startup | Pod not Ready within the sample service's 180-second startup budget | Do not route new traffic; investigate or restore image |
| Restarts/OOM | New OOMs or repeated restarts after warm-up phase | Halt expansion; compare resources and runtime errors |
| Configuration | Any Pod in the target group holds the wrong revision after the convergence deadline | Hold step, trace source, and restore if error budget exceeded |
| Discovery/LoadBalancer | Mandatory call path fails to locate the right instance/port | Halt expansion; restore corresponding config or image |
| Rollback viability | Old credentials revoked or data compatibility broken | Stop automated image rollback; switch to prepared recovery plan |

Error rates require a clear denominator: eligible requests for that measurement, same endpoint or business group, within the same time window. Define upfront which errors count; do not redefine metrics to beautify results after a regression appears.

Do not fold canary metrics into system-wide aggregates and conclude there are no errors. A small failing group can be drowned out by high traffic on the stable group.

### 5.1. Distinguish Three Decisions

- **Hold:** insufficient evidence to expand while current scope still meets serving conditions.
- **Roll back:** regression exceeds criteria and baseline state remains recoverable.
- **Remediate via alternative path:** data, credentials, or external conditions invalidated the rollback path.

If both V0 and V1 degrade together due to a shared downstream, restoring V0 may not solve the root cause. Still mitigate impact and follow incident procedures; do not prolong the experiment solely to prove V1 innocent.

### 5.2. Observe Along the Right Dimensions

Dashboards should distinguish `releaseId`, stable/canary groups, namespaces, and business routes. Pod names help investigate logs; manage metric label cardinality to avoid series explosion.

Observe at minimum:

- Errors, latency, and business outcomes per group.
- Ready Pod counts, restart counts, OOMs, and startup duration.
- Demo/revision configuration keys active on each Pod.
- Kubernetes API call errors, reconnects, or unusual throttling spikes.
- Discovery results and actual downstream paths used by LoadBalancer.
- Watcher notification delivery outcomes and configuration convergence times.

HTTP 200 from Actuator or Pod `Running` status is not sufficient proof of configuration values and business correctness. Spring Boot documents readiness/liveness and probe limits in [Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

## 6. Isolate Canary Across Both Traffic and Configuration

Both groups can use two Deployments and two Services:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: learning
spec:
  selector:
    app: catalog-api
    track: stable
  ports:
    - name: http
      port: 8080
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api-canary
  namespace: learning
spec:
  selector:
    app: catalog-api
    track: canary
  ports:
    - name: http
      port: 8080
      targetPort: http
```

Each Deployment's selector must also include the matching `track`, aligned with Pod labels. Never let two Deployment selectors overlap. This design applies to workloads structured for this model; do not arbitrarily edit immutable selectors on an existing Deployment.

If the business Service selects only `app: catalog-api`, it can unintentionally route to canary Pods. Service Pod selection is described in [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/).

A router can split traffic between the two Services by weight or user rules. The manifest above only separates targets; it does not configure a 5% or 25% split. Switching a Service selector wholesale from stable to canary changes target groups, not traffic weighting.

### 6.1. Check Paths That Can Bypass the Router

Even when a router splits traffic, verify:

- Can callers using `DiscoveryClient` see the canary Service outside allowed lists?
- Which Service name does the caller's LoadBalancer pick, and does it cache instances?
- Do any jobs, consumers, or cron tasks perform business side effects without passing through the HTTP router?
- Does canary share a mutable ConfigMap with stable?
- Does Watcher map one source to both Services?
- Do both groups write to shared caches/messages/schemas that V0 cannot parse?

A canary receiving zero external traffic while running a data-writing scheduler can still impact the system immediately upon startup.

### 6.2. Isolate Configuration Watcher

Changing source labels or annotations can widen refresh scope beyond expectations. When upgrading an application group, lock down:

1. Which controller owns that group.
2. Which namespaces and source sets are watched.
3. Which application/Service names receive notifications.
4. Which scope HTTP or Bus delivers notifications to.
5. Which mappings are removed or restored upon rollback.

Do not assume adding Watcher replicas or running W0/W1 concurrently against the same source guarantees single delivery. Coordination mechanisms, labels, and defaults must be verified per exact version. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

If the initial wave aims only to upgrade the image, keep configuration steady and defer refresh mechanism changes to a separate step. Reflect this in the written plan rather than leaving it as an implicit understanding.

## 7. Bind Images to Recoverable Configuration Revisions

### 7.1. Use Versioned Sources for Release Configuration

In the example, each revision has its own name:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config-r17
  namespace: learning
immutable: true
data:
  application.yaml: |-
    demo:
      banner: "Verified baseline configuration"
      config-revision: "r17"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config-r18
  namespace: learning
immutable: true
data:
  application.yaml: |-
    demo:
      banner: "Candidate configuration"
      config-revision: "r18"
```

Once a ConfigMap's data is marked immutable, do not edit its `data` to create the next version. Create a new name and update the workload's reference. This rule is documented in [Immutable ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/#immutable-configmaps).

Versioned names and `immutable` do not guarantee the data itself is valid; they identify and preserve verified snapshots. Do not delete and recreate under the same name to bypass immutability while recovery may still be needed.

If the application loads ConfigMaps via the Spring Cloud Kubernetes API, place the versioned source name in startup configuration and verify effective values. If using mounted files as shown next, put the ConfigMap reference in the Pod template. These two paths carry different RBAC requirements.

### 7.2. Example Pod Template Explicitly Referencing Configuration

The following manifest illustrates a **new lab Deployment** for the stable group. Prepare a suitable namespace and images beforehand; `IMAGE_V0_BY_DIGEST` is a placeholder to replace with a real image.

Both lab images V0/V1 need a web app on port 8080, Actuator with appropriate probes, and packaged configuration:

```yaml
spring:
  config:
    import: "file:/etc/catalog-config/application.yaml"
management:
  endpoint:
    health:
      probes:
        enabled: true
```

This is a file-reading example, requiring no extra Kubernetes starters just to mount a volume. For applications with multiple import sources, preserve the application's actual source list; do not let this snippet accidentally replace existing sources.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: learning
spec:
  replicas: 3
  revisionHistoryLimit: 10
  minReadySeconds: 15
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: catalog-api
      track: stable
  template:
    metadata:
      labels:
        app: catalog-api
        track: stable
      annotations:
        example.com/config-revision: "r17"
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: IMAGE_V0_BY_DIGEST
          ports:
            - name: http
              containerPort: 8080
          volumeMounts:
            - name: app-config
              mountPath: /etc/catalog-config
              readOnly: true
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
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
      volumes:
        - name: app-config
          configMap:
            name: catalog-config-r17
```

To derive a separate canary Deployment from this template, update **together**:

- `metadata.name` to `catalog-api-canary`.
- `replicas` to the selected test replica count.
- `spec.selector.matchLabels.track` and `spec.template.metadata.labels.track` to `canary`.
- Image to V1; initially keep ConfigMap R17.

Do not change Pod labels while forgetting Deployment/Service selectors. When moving to the R18 configuration step, update both the ConfigMap name in `volumes` and the revision annotation together in the managed manifest.

Annotations only declare desired metadata. To know which revision the application actually loaded, you need an application signal, such as an internal endpoint or startup log for a non-sensitive demo key. An endpoint like `/internal/release` is a custom contract, not a built-in Spring Boot endpoint.

### 7.3. Understand Limits of Rollouts and Probes

`maxUnavailable: 0` requires maintaining available replicas during rollout, but still requires quota and capacity for `maxSurge`. It does not guarantee zero request errors in every situation.

`progressDeadlineSeconds` detects stalled rollouts. Kubernetes reports a `ProgressDeadlineExceeded` condition; that condition itself does not run a rollback automatically. See [Failed Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#failed-deployment).

Startup/readiness/liveness probes must make sense for the application. Do not use liveness to mass-restart Pods merely because a shared downstream is degraded. Passing probes also do not test full business transactions.

`PodDisruptionBudget` does not replace rollout strategies or capacity planning; understand its scope regarding voluntary vs involuntary disruptions. See [Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/).

## 8. Collect Evidence Before and After Each Step

Commands in this lesson use PowerShell in a prepared lab environment. They illustrate operator actions, not a directive to execute a production upgrade immediately.

### 8.1. Before Changes

```powershell
kubectl config current-context
kubectl -n learning get deployment catalog-api -o yaml
kubectl -n learning rollout history deployment/catalog-api
kubectl -n learning get pods -l app=catalog-api -o wide
kubectl -n learning get service catalog-api -o yaml
kubectl -n learning get configmap catalog-config-r17 -o yaml
```

Compare at least image, config reference, ServiceAccount, probes, selectors, and replicas. For Secrets, save only necessary references and usability evidence; do not dump entire values as a "quick backup."

Record the specific known-good Deployment revision, such as `12`, after inspecting details:

```powershell
kubectl -n learning rollout history deployment/catalog-api --revision=12
```

Do not treat "immediately preceding revision" as synonymous with "known-good revision." Between two releases there may have been configuration edits or failed rollouts.

### 8.2. After Creating/Updating the Candidate Group

```powershell
kubectl -n learning rollout status deployment/catalog-api-canary --timeout=180s
kubectl -n learning get pods -l app=catalog-api,track=canary -o wide
kubectl -n learning get endpointslice -l kubernetes.io/service-name=catalog-api-canary
```

EndpointSlice here is how the operator inspects Service addresses; it does not change which Kubernetes API `DiscoveryClient` inside the application uses.

Pick a specific Pod to read logs and check revision:

```powershell
$podName = 'SELECTED_CANARY_POD_NAME'
kubectl -n learning logs $podName -c app --tail=200
kubectl -n learning describe pod $podName
```

If the container restarted and previous logs exist:

```powershell
kubectl -n learning logs $podName -c app --previous --tail=200
```

Cross-check this evidence with dashboards and business tests. `rollout status` completing reflects only rollout conditions; it does not replace the observation window in section 5.

### 8.3. When Discrepancies Appear, Inspect the Right Layer

| Symptom | Targeted investigation direction |
| --- | --- |
| Pod fails to create/schedule | Image pull, quotas, scheduling, and ConfigMap/Secret references |
| Pod starts yet returns 403 to Kubernetes API | Actual ServiceAccount, verbs, resources, and namespace |
| Configuration values differ | Source name, profile, prefix, and higher-precedence `PropertySource` |
| Discovery sees wrong port/instances | Service, endpoint set, and discovery settings |
| Downstream calls fail after upgrade | LoadBalancer path, instance cache, timeouts, and API compatibility |
| Watcher sends successfully yet beans stay stale | Source reload timing and bean lifecycle |
| Only some Pods fail | Image/config revision and status of those specific Pods |

Do not use cluster-wide RBAC changes or disable compatibility verification to make symptoms disappear and keep expanding.

## 9. Runbook to Roll Back to a Known-Good Version

A runbook needs a decision-maker and an executor, recovery deadline, exact artifacts, ordered steps, and exit checks.

### Step 1: Halt Expansion and Prevent Further Changes

Stop pipeline promotion or deployment tooling. Identify what manages desired state so the next reconciliation loop does not re-apply V1 automatically.

If using Helm/GitOps, update or revert the release/commit in the managed source per that workflow. Do not leave a direct cluster edit as a temporary state that a controller soon overwrites.

Do not equate "pipeline stopped" with "V1 Pods stopped serving." Routing steps must follow.

### Step 2: Reduce Serving-Path Impact

With stable/canary groups, shift candidate traffic back to the stable group with confirmed sufficient capacity, then let in-flight requests/connections drain via the application's graceful shutdown mechanism.

For workers/consumers, use corresponding handling for in-flight messages; removing HTTP routes alone does not stop their effects.

If the issue involves Watcher, stop misrouted notifications to the affected group before recreating Pods. With shared controllers, avoid halting the entire controller without evaluating other application groups.

### Step 3: Confirm Baseline State Remains Recoverable

Quick check:

- V0 is still pullable and runnable in the current environment.
- R17 and required Secrets/credentials still exist and remain accepted.
- Role/RoleBindings and NetworkPolicies still permit V0's mandatory paths.
- V0 can still read any data/messages/schemas produced.
- Routing, Services, and Watcher mappings can be restored cleanly.
- The exact known-good revision or manifest set is selected.

If any condition fails, do not proceed with an automated image rollback blindly. Switch to the prepared recovery or forward-fix plan while mitigating user impact.

### Step 4: Restore the Exact Scope of State

There are two primary options:

| Recovery method | When applicable |
| --- | --- |
| Restore known-good declarative manifests/release | Multiple resources and configurations must return to one coherent combination |
| `kubectl rollout undo` | Only the saved Pod template needs restoring and external resources still match |

Example for the lab Deployment, after confirming revision 12 holds V0 and references R17:

```powershell
kubectl -n learning rollout undo deployment/catalog-api --to-revision=12
kubectl -n learning rollout status deployment/catalog-api --timeout=180s
kubectl -n learning get pods -l app=catalog-api,track=stable -o wide
```

The revision-selection syntax is documented in [kubectl rollout undo](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_undo/).

Deployment rollback restores only the revision's Pod template. It does not revert ConfigMap/Secret contents, Services, RBAC, HPAs, desired replica counts, or business data to older versions. A ConfigMap reference in the template may point back to R17, yet the R17 object itself must still exist intact and usable. See [Rolling Back a Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-back-a-deployment).

For instance, changing only the image via `set image` can leave R18 referenced in volumes or environment variables. Prefer restoring a verified combination rather than manually stitching together states never tested together.

### Step 5: Verify Recovery by Outcome, Not by Command Exit Code

After tooling reports completion:

1. Confirm every serving Pod runs the right V0 image.
2. Confirm the application loads R17 properly and can use required Secrets.
3. Verify discovery, LoadBalancer paths, and critical business transactions.
4. Confirm error rates and latency return within acceptable thresholds rather than merely dropping because traffic stopped.
5. Verify no Watcher or controller pushes wrong configuration into the restored group.
6. Re-monitor across the agreed confirmation window.

Scale down or zero out the canary group only after determining impact on requests, messages, and background tasks. If keeping Pods for forensics, isolate traffic/triggers causing side effects; leaving a Pod running may keep schedulers active.

### Step 6: Document Root Cause and Retry Conditions

Record the failed combination, triggering signal, timestamp, blast radius, and restored combination. Retry only after a change addresses the root cause or new verification exists; do not repeatedly rerun the same rollout hoping for luck.

## 10. Changes That Invalidate the Rollback Path

### 10.1. Changing Configuration Structure

If R18 renames `client.timeout-ms` into a structure V0 cannot read, either keep a compatibility phase or retain R17 for V0.

Do not assume adding a property is always harmless: binding, validation, or application code may reject new values. Deleting a property and refreshing also does not guarantee reverting values already held inside beans.

### 10.2. Credential Rotation

Keeping an old Secret reference will not help V0 if the downstream system already revoked that credential. Overlap windows and client transition mechanics must be defined in the Secret rotation procedure.

If reusing the old credential is disallowed, recovery may require configuring V0 to use the new compatible credential, or rolling forward a patched image. Verify that path beforehand rather than merely saving an old Secret snapshot.

### 10.3. Data and Communication Contract Changes

While V0/V1 coexist, avoid immediately deleting fields V0 still reads or publishing messages only V1 understands.

One design pattern is adding compatibility first, migrating consumers gradually, and removing old parts only after the rollback window closes. For persisted writes, distinguish "stopping V1" from "reverting side effects V1 already created." Those two actions are not equivalent.

Do not run reverse migrations or delete data to make an old image start without a data-preservation plan and corresponding tests.

### 10.4. Narrowing Permissions or Switching Controllers Too Early

If permissions V0 needed were removed or W0 configuration was deleted, the old image may fail after rollback. Retain recovery-critical components for the agreed window while scoping them tightly; do not retain excess permissions indefinitely.

Once the rollback window closes, removing R17, dropping temporary compatibility, and narrowing permissions becomes an explicit step. From that point forward, recovery procedures rely on the new baseline state.

## 11. Rehearsing With a Concrete Scenario

Suppose `catalog-api` has three stable replicas running V0 + R17. The plan upgrades the image to V1 first, then changes configuration to R18.

### Attempt One: Catching an Issue From Canary

Canary V1 + R17 receives representative traffic. In a 5-minute window with 1,200 eligible requests, 18 fail: a 1.5% error rate. The stable group on the same route stays within thresholds. Logs show V1 picks the wrong port on a downstream via discovery.

Checking against the example criteria in section 5:

- Sample size is sufficient.
- Errors exceed 1%.
- Evidence links to a difference in V1.
- V0 + R17 remains recoverable.

The decision is to halt expansion and drain canary traffic back to stable. Do not advance configuration data to R18 while the image bug remains unresolved.

### Attempt Two: Isolating a Configuration Regression

After fixing and re-verifying V1 + R17, the entire target group stabilizes. The next step tests V1 + R18 in a small scope; several Pods fail to converge to the expected configuration revision.

If V0 does not support R18, rolling back to V0 must also restore the R17 reference. If the issue lies solely in the configuration payload and V1 + R17 remains healthy, you can restore R17 on V1 per the verified matrix without necessarily changing the image.

The rehearsal must measure execution time and verify outcomes rather than merely checking whether the rollback command returned exit code 0.

### Recovery Budget

You can estimate:

```text
Recovery time =
  detection and decision time
  + routing switch / blast-radius reduction time
  + resource restoration and startup time
  + serving-state verification time
```

If required recovery is faster than pulling and starting V0, pre-provision capacity in the stable group or change the deployment strategy. A target RTO written in a document does not create that recovery capability on its own.

## 12. Upgrade Plan Completion Criteria

Before expanding across the full fleet, ensure all of the following are in place:

- Compatible version set, actual dependencies, and image digests locked down.
- Active Spring Cloud Kubernetes feature scope clearly defined.
- V0/V1 matrix covering configuration, controllers, and data during coexistence.
- Artifacts, permissions, and credentials needed for recovery remain usable.
- Canary routing, configuration sources, and Watcher scope isolated properly.
- Error/latency thresholds, health conditions, sample sizes, and observation windows defined clearly.
- Decision-makers, promotion halts, and recovery runbooks rehearsed.
- Evidence that every replica runs the right image/config and business flows still work.
- Rollback window and subsequent cleanup of unused resources, permissions, and temporary compatibility scheduled.

A phased upgrade succeeds when each step has a clear scope, evidence-backed decision gates, and an intact recovery state. A solid plan answers both questions: **when to expand V1** and **when, and how, to return the system to a known-good combination**.
