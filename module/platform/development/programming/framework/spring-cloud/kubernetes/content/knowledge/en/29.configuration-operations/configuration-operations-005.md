# Choosing In-Place Updates vs. Creating New Configuration Resources

## Objectives and Scope

In the **Configuration Operations** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson helps you decide how to deliver a ConfigMap/Secret change to a Spring application: edit the resource currently in use, or create a newly versioned resource and switch the application over to it.

This decision affects blast radius, bean refresh behavior, Pod rollouts, canarying, and rollback capability. It also determines whether you genuinely need Configuration Watcher or Kubernetes API read permissions inside the application.

After this lesson, you will be able to:

- Distinguish between updating data, switching configuration references, and applying configuration inside the process.
- Choose among stable names, versioned names, and `immutable` resources.
- Explain why editing a ConfigMap does not automatically roll out a Deployment or refresh every Spring bean.
- Design a workflow for deployment, verification, rollback, and cleaning up old resources.
- Practice observing the difference between a changed mounted file and the value Spring is actively using.

Prerequisites: ConfigMaps, Secrets, Deployments, volume mounts, environment variables, and Spring Boot configuration. API integration and Configuration Watcher examples use Spring Cloud Kubernetes **3.3.x** as a reference baseline; application examples use Spring Boot **3.5.x**. Real projects must use a compatible BOM/release train and verify the behavior of the active version.

The lab uses dummy data with no credentials. Illustrative commands target a test cluster; they do not deploy a complete Spring Cloud Kubernetes system on their own.

## 1. Two Primary Strategies and One Hybrid Option

### 1.1. In-Place Update: Keep the Name, Replace the Content

For example, resource `shop/orders-config` currently holds business revision `R001`. You update that exact object to contain `R002`. Consumers reading by this name keep using the same reference and may pick up the new content according to their configuration-loading mechanism.

```text
Before: orders-config → R001 content
After:  orders-config → R002 content
```

The convenience is not having to rename the source on every update. The trade-off is that the resource name no longer uniquely identifies a single set of values over the application's lifecycle.

### 1.2. Create a New Resource: Keep the Old Version, Switch References

You create `orders-config-r002`, keep `orders-config-r001`, and switch the workload or source configuration from the old name to the new name:

```text
orders-config-r001 → R001 content
orders-config-r002 → R002 content

Old Pods reference r001; new Pods reference r002.
```

Creating the resource and switching consumers are two separate steps. Creating `orders-config-r002` alone does not alter the application's `volumes[].configMap.name`, `envFrom`, or `spring.cloud.kubernetes.config.sources`.

### 1.3. Hybrid: Stable Name with Proactive Restart/Rollout

A system can edit `orders-config`, then mutate the Pod template or use a controller to roll out the application. This is still an in-place-modified configuration resource, even though the application picks up the change via a fresh startup.

The hybrid strategy is useful when you want to avoid hot refresh while keeping a stable source name. However, it does not automatically retain the old configuration content for rollback.

## 2. Distinguish Three States Before Choosing a Deployment Method

| State | Example | Verification question |
| --- | --- | --- |
| Data stored in Kubernetes API | ConfigMap already contains `R002` | Which object, UID, and content/revision are stored? |
| Data distributed to Pod/client | Mounted file has `R002`, or API cache received the change | Has the Pod/client seen the new source yet? |
| Value actively used by the application | Bean or HTTP client is still built from `R001` | Which revision is the business path actually using? |

Never infer the third state solely from the first. A ConfigMap valid in YAML/Kubernetes can still hold values unsuitable for the application, such as a negative timeout or an unsupported enum name.

Reasoning example: the ConfigMap update succeeds at 10:00, the file inside the Pod changes at 10:01, but the bean binds only at startup. At 10:02, the file has `R002` while business logic still runs with `R001`. This is not necessarily a Kubernetes watch bug; the application simply lacks a mechanism to reapply the value.

Revision names should be intentionally designed business data, such as `demo.revision: R002`. Do not use `resourceVersion` as an arithmetic release counter or timestamp. Object versioning mechanics are described in [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/).

## 3. The Loading Path Determines the Effect of In-Place Updates

| How the application receives config | When editing the same ConfigMap/Secret | Remaining work required |
| --- | --- | --- |
| Environment variables via `env`/`envFrom` | Does not update the running process's environment | Recreate Pods or run an appropriate restart workflow |
| Standard volume mount | Files may update after a propagation delay | Application must re-read and apply the values |
| Mount via `subPath` | Does not receive ConfigMap updates via standard mount sync | Redesign the mount or recreate Pods |
| Spring Cloud Kubernetes API reading | Depends on chosen sources and configured refresh | Confirm notifications, reload sources, and update required beans |
| Config read once at startup | Values inside the process stay unchanged | Rollout/restart if no supported update mechanism exists |

Kubernetes documents volume updates as an eventually consistent convergence process, whereas environment variable configuration does not update automatically; see [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/). Never pick a fixed sleep duration and assume every Pod has received the data.

In particular, a Deployment rolls out only when the Pod template changes. Editing the data of a referenced ConfigMap does not mutate `.spec.template`; see [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/). Reloader controllers or extra deployment tools may introduce different behavior, so document clearly which component triggers rollouts.

## 4. When Is an In-Place Update a Reasonable Choice?

In-place updates fit when changes are small, the application supports safe runtime application, a transient window of non-converged replicas is acceptable, and per-replica verification exists.

Candidates worth evaluating:

- Toggling a feature where both states are compatible with the current application.
- Adjusting a business threshold with explicit range validation and a clear refresh path.
- Tuning a dynamic configuration that the application actively reads and swaps via snapshot.

Not every feature flag is safe: if enabling a flag changes a data contract or requires a new schema, its risk level can equal a full software release.

### 4.1. A Controllable In-Place Update Workflow

```mermaid
flowchart LR
    V[Validate values and compatibility] --> U[Update source with conflict control]
    U --> D[Monitor data distribution]
    D --> R[Refresh or re-read per design]
    R --> C[Verify revision per replica]
    C --> M[Monitor business impact]
```

Before writing, retain the approved configuration snapshot and identify the authorized updater. When multiple actors/controllers can write, use appropriate conflict detection; never let a stale configuration overwrite a change someone else just approved.

Set completion criteria, such as "all serving Pods have applied R002 and the error rate does not exceed the agreed threshold." An API HTTP 200 or a single refresh log does not satisfy that criterion on its own.

### 4.2. Trade-Offs You Must Accept

If 20 replicas read the same source name, an in-place edit can affect all 20 without passing through Deployment Pod replacement pacing. Canarying by rolling out a single Pod will not isolate configuration if old Pods are also watching that same mutable source.

Rollback requires another write of known-good content, followed by waiting for distribution and application again. It does not happen automatically when rolling back an image or Pod template. The old configuration in Git must also still be compatible with current system state.

For changes spanning multiple properties, design consistent validation and application inside the application. Never assume rebinding multiple beans forms an atomic transaction for all in-flight requests.

## 5. When Should You Create a New Versioned Resource?

Prefer evaluating this strategy when you need to tie configuration to a release, isolate canary cohorts, preserve evidence of what ran, or change components initialized only once.

Self-contained example: application image `2.1` uses config schema `v1`, while image `2.2` uses schema `v2`. A shared mutable name could cause `2.1` Pods to receive `v2` config during rollout. Creating two sources and pinning exact references controls that coexistence scenario.

### 5.1. Using `immutable` to Prevent Editing Released Data

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config-r002
  namespace: shop
  labels:
    app.kubernetes.io/name: orders
    config.example.com/revision: r002
immutable: true
data:
  application.yaml: |
    demo:
      revision: R002
      feature-enabled: true
```

`immutable: true` prevents modifying the object's data and cannot be toggled back to mutable. It does not make all metadata immutable. Never delete and recreate the same name to pretend it is still the old configuration: the UID changes and Pods holding old mounts must be handled via proper lifecycle management.

Secrets also support immutability. Kubernetes notes that deleting/recreating does not automatically swap existing Pod mounts; see [Immutable Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#immutable-secrets). An immutable resource does not by itself create a retention policy or rollout mechanism.

Merely naming something with an `r002` suffix while still allowing arbitrary edits does not yield a trustworthy snapshot. Combine data immutability, write permissions, and an appropriate release workflow.

### 5.2. Pinning Consumers to a Specific Source

```yaml
# Illustrative Pod template snippet
spec:
  template:
    metadata:
      annotations:
        config.example.com/revision: R002
    spec:
      volumes:
        - name: application-config
          configMap:
            name: orders-config-r002
            optional: false
```

Changing the volume source name in the Pod template causes the Deployment to roll out Pods with the new template. Annotations here aid observing deployment intent; they do not prove Spring has read `R002`.

Create and validate the new source first, then switch the reference. If a required configuration does not exist yet, let the workflow fail fast rather than using `optional` or defaults to mask a release missing data.

### 5.3. Rollback with Explicit References

Retain `orders-config-r001` for as long as needed. When reverting, point the template/source selector back to the known-good reference set and re-verify application state.

`kubectl rollout undo` only restores the Pod template from history; it does not automatically restore the contents of an overwritten mutable ConfigMap. Even with versioned names, rollback still fails if the old object was cleaned up, old credentials are no longer valid, or the old image is incompatible with external data.

## 6. Spring Cloud Kubernetes Needs Explicit Source Selection and Refresh Handling

### 6.1. Application Name Differs from Versioned Resource Name

In the Spring Cloud Kubernetes 3.3.x API-reading model, declare sources by explicit name/namespace when pinning versions:

```yaml
spring:
  application:
    name: orders
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        include-profile-specific-sources: false
        sources:
          - name: orders-config-r002
            namespace: shop
```

This is only the source configuration, not the application's complete dependencies/RBAC. Choose a config starter matching your client type and compatible BOM. Do not combine Config Data import and bootstrap as two overlapping loading mechanisms; see [Kubernetes PropertySource implementations 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

`sources` and source naming rules are described in [Using a ConfigMap PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html). The example disables profile-specific sources to make single-snapshot selection easier to observe; projects using profiles must explicitly define the corresponding source set.

When `orders-config-r003` is created, an application pinned to `r002` does not automatically switch sources merely because a new name appeared in the namespace. Update the selector/reference via the designed deployment mechanism. Never place the sole pointer to a new source inside the very object the application does not yet know how to look up.

Also check configuration precedence: an environment variable or another parameter can override values from files/PropertySources. Record effective sources during diagnostics; do not inspect only ConfigMap contents.

### 6.2. Watcher Identifies Target Applications, Not Their Source Pinning

Example of a mutable source whose name differs from the application's `spring.application.name`:

```yaml
metadata:
  name: orders-runtime
  namespace: shop
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: orders
```

In the 3.3.x baseline, these labels/annotations relate to how Configuration Watcher selects sources and target applications for notifications. It does not rewrite `orders`'s `spring.cloud.kubernetes.config.sources` or volume sources. See [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Therefore, creating a new versioned source annotated with `apps: orders` and firing a refresh may still cause the application to re-read the pinned old versioned source. Clarify who updates references and when.

Do not enable Watcher for every release snapshot if the application only loads configuration during rollouts. Doing so generates unnecessary notifications without changing source selection.

### 6.3. Refresh Does Not Mean Every Java Object Is Recreated

`@RefreshScope`, configuration rebinding, and bean lifecycles have their own limits. For example, a client or pool created once may retain old values even after Environment changes; adding an annotation on one class does not automatically refresh the entire dependency graph. See [Spring Cloud Context 4.3](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html).

When deleting a property, do not assume refresh always restores the intended default or clears stale bean state. For unverified change types, rolling out from a complete source is usually easier to reason about than partial in-process updates.

Internal reloading via `spring.cloud.kubernetes.reload.*` is marked deprecated in this documentation baseline; do not treat it as a default switch to apply every change. See [PropertySource Reload 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/propertysource-reload.html).

## 7. Decision Matrix

| Scenario | Approach to evaluate first | Decision criteria |
| --- | --- | --- |
| Small dynamic parameter with validation and safe refresh | In-place update | Tolerates propagation delay and temporary replica skew |
| Config used only at startup | New versioned resource + rollout, or stable name + controlled rollout | Requires new Pods to apply and a clear retention plan for old versions |
| Independent configuration canary needed | New resource per cohort | Old Pods do not watch the same modified mutable source |
| Key rename/removal or major schema change | New snapshot + compatibility-tested rollout | Do not rely on partial refresh assumptions |
| Credential rotation | Dedicated rotation workflow, potentially using a new versioned Secret | External system behavior, overlap window, and client reload mechanics |
| Config shared across multiple applications | Split by owner/lifecycle if needed; choose per-group strategy | Full visibility of consumers and blast radius |
| Emergency update | Rehearsed path with application evidence | Urgency does not eliminate technical constraints |

These choices are design directions to verify in your specific system. Never apply a rule like "small changes always go in-place" if that change can break compatibility or affect multiple applications.

## 8. Multiple Config Sources and Secrets Require Extra Conditions

### 8.1. A Single Release May Span Multiple Objects

Consider a release bundling image `2.2`, ConfigMap `r002`, and Secret `s005`. Creating two new resources does not establish an atomic transaction between them. Updating both references in a single Pod template gives new Pods a deterministic set of references, yet you must still verify existence, readability, and compatibility of each source.

Record the release bundle as non-sensitive metadata:

```text
release: orders-2026-11-25-02
image: orders@sha256:<image-digest>
configmap: shop/orders-config-r002
secret: shop/orders-credentials-s005
expected-config-revision: R002
```

The digest in the example is an illustrative placeholder, not a real image. Never put Secret values into release records. If configuration spans multiple files, the application must still verify that active values form a valid coherent set; never assume reading multiple distinct sources yields an atomic snapshot.

### 8.2. Swapping a Secret Does Not Mean Credential Rotation Is Complete

Creating a new Secret only changes where data is stored in Kubernetes. The credential-consuming system, such as a database, must also accept the new credential. Running clients/pools must reload or be replaced via an appropriate mechanism.

A possible sequence: prepare new credential → confirm acceptance → create new resource → deploy small cohort → deploy remainder → confirm no reliance on old credential → revoke per design. Each step must match the credential type and actual provisioning mechanics.

If an old credential was revoked or compromised, reverting to the old Secret name will not restore login capability and may conflict with incident response goals. Rollback decisions must consider state outside Kubernetes.

Retaining multiple Secret versions also expands the credential footprint and protection scope. Retain them only for a justified window, restrict permissions, and keep data out of logs/diffs; see [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

## 9. Practice: Observing the Difference Between Source and Bound Values

### 9.1. Lab Prerequisites

Use a dedicated `config-choice-lab` namespace on a test cluster. No reloader controller or automatic watcher should modify this lesson's Deployment. Build a Spring Boot image from the example code below, with the web starter, listening on port 8080, and containing `cat` to inspect dummy files inside the container.

The image in the Deployment example is an illustrative placeholder that must be replaced with a built/published image reachable by the cluster. This lesson does not provide a pre-built registry or image.

The lab application uses only Spring Boot reading a mounted file at startup, without adding a Kubernetes Config starter or refresh mechanism. The goal is to observe this exact boundary before deciding whether dynamic integration is needed.

### 9.2. Application Returning the Active Revision

```java
package example.configdemo;

import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
@EnableConfigurationProperties(ConfigDemoApplication.DemoSettings.class)
public class ConfigDemoApplication {

    private final DemoSettings settings;
    private final String podName;

    public ConfigDemoApplication(DemoSettings settings, Environment environment) {
        this.settings = settings;
        this.podName = environment.getProperty("HOSTNAME", "local");
    }

    public static void main(String[] args) {
        SpringApplication.run(ConfigDemoApplication.class, args);
    }

    @GetMapping("/config-state")
    public Map<String, Object> state() {
        return Map.of(
                "pod", podName,
                "revision", settings.revision(),
                "featureEnabled", settings.featureEnabled());
    }

    @ConfigurationProperties(prefix = "demo")
    public record DemoSettings(String revision, boolean featureEnabled) {
        public DemoSettings {
            if (revision == null || revision.isBlank()) {
                throw new IllegalArgumentException("demo.revision is required");
            }
        }
    }
}
```

The record bean in this lesson binds at startup; the endpoint returns that bean's state without re-reading the file on every request. `demo.revision` holds only a public exercise label.

Load the file using `SPRING_CONFIG_IMPORT=file:/etc/orders/application.yaml`. This is a required import without an `optional:` prefix. How Config Data works and source precedence are described in [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

### 9.3. Creating Mutable ConfigMap R001

In PowerShell, set the verified lab context and create an isolated namespace:

```powershell
$labContext = 'training-cluster'
$demoImage = 'registry.example.com/training/orders-config-demo:1.0.0'
# Replace $demoImage with the actual lab image before deploying.

@'
apiVersion: v1
kind: Namespace
metadata:
  name: config-choice-lab
'@ | kubectl --context $labContext apply -f -
```

The function below creates/updates dummy ConfigMaps in the exercise namespace:

```powershell
function Set-LabConfigMap {
    param(
        [string]$Name,
        [string]$Revision,
        [bool]$FeatureEnabled,
        [bool]$Immutable = $false
    )

    $featureText = $FeatureEnabled.ToString().ToLowerInvariant()
    $immutableText = $Immutable.ToString().ToLowerInvariant()
    $manifest = @"
apiVersion: v1
kind: ConfigMap
metadata:
  name: $Name
  namespace: config-choice-lab
immutable: $immutableText
data:
  application.yaml: |
    demo:
      revision: "$Revision"
      feature-enabled: $featureText
"@

    $manifest | kubectl --context $labContext apply -f -
    if ($LASTEXITCODE -ne 0) { throw 'Failed to write lab ConfigMap.' }
}

Set-LabConfigMap -Name 'orders-config-live' -Revision 'R001' -FeatureEnabled $false
```

### 9.4. Deploying Two Replicas Referencing the Chosen Source

```powershell
function Set-LabDeployment {
    param(
        [string]$ConfigMapName,
        [string]$ExpectedRevision
    )

    $manifest = @"
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-demo
  namespace: config-choice-lab
spec:
  replicas: 2
  revisionHistoryLimit: 3
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: orders-demo
  template:
    metadata:
      labels:
        app: orders-demo
      annotations:
        config.example.com/revision: "$ExpectedRevision"
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: $demoImage
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_IMPORT
              value: file:/etc/orders/application.yaml
          volumeMounts:
            - name: config
              mountPath: /etc/orders
              readOnly: true
          readinessProbe:
            httpGet:
              path: /config-state
              port: http
            periodSeconds: 2
      volumes:
        - name: config
          configMap:
            name: $ConfigMapName
            optional: false
"@

    $manifest | kubectl --context $labContext apply -f -
    if ($LASTEXITCODE -ne 0) { throw 'Failed to update lab Deployment.' }
    kubectl --context $labContext -n config-choice-lab rollout status deployment/orders-demo --timeout=300s
    if ($LASTEXITCODE -ne 0) { throw 'Lab rollout did not complete.' }
}

Set-LabDeployment -ConfigMapName 'orders-config-live' -ExpectedRevision 'R001'
```

The lab readiness probe only proves the endpoint responds; it does not compare the expected revision against the active revision. Real systems require proper readiness/verification criteria rather than copying this probe as-is.

Select one Pod to observe:

```powershell
$podJson = kubectl --context $labContext -n config-choice-lab get pods -l app=orders-demo -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to retrieve lab Pods.' }
$pods = $podJson | ConvertFrom-Json
$podName = $pods.items[0].metadata.name

kubectl --context $labContext -n config-choice-lab exec $podName -- cat /etc/orders/application.yaml
kubectl --context $labContext -n config-choice-lab port-forward "pod/$podName" 18080:8080
```

In another terminal:

```powershell
Invoke-RestMethod -Uri 'http://localhost:18080/config-state'
```

Expect revision `R001`. Port-forwarding to one Pod verifies only that Pod; do not treat it as evidence for the entire Deployment.

### 9.5. Editing the Same ConfigMap to R002

In the terminal where the functions are defined, after stopping port-forward if needed:

```powershell
Set-LabConfigMap -Name 'orders-config-live' -Revision 'R002' -FeatureEnabled $true
kubectl --context $labContext -n config-choice-lab get pods -l app=orders-demo
kubectl --context $labContext -n config-choice-lab exec $podName -- cat /etc/orders/application.yaml
```

Repeat the file inspection command until `R002` appears; do not assume it appears instantaneously. Then reopen port-forward to **the exact same running Pod** and call `/config-state`.

Observed results in the described environment:

| Observation point | Revision after file converges |
| --- | --- |
| ConfigMap in API | `R002` |
| File `/etc/orders/application.yaml` | `R002` |
| Bean in un-restarted/un-refreshed process | `R001` |

If the Pod was replaced by another component or the process restarted, results may differ. Reconcile Pod UID, startup timestamp, and controllers in the environment, not just Pod names or replica counts.

Distinguishing file updates from environment/process updates is also illustrated in [Updating Configuration via a ConfigMap](https://kubernetes.io/docs/tutorials/configuration/updating-configuration-via-a-configmap/).

### 9.6. Switching to Immutable Snapshots and Rolling Out

Create both snapshots first; do not delete the mutable source still in use:

```powershell
Set-LabConfigMap -Name 'orders-config-r001' -Revision 'R001' -FeatureEnabled $false -Immutable $true
Set-LabConfigMap -Name 'orders-config-r002' -Revision 'R002' -FeatureEnabled $true -Immutable $true

# Establish an explicitly versioned baseline.
Set-LabDeployment -ConfigMapName 'orders-config-r001' -ExpectedRevision 'R001'

# Switch to the new version.
Set-LabDeployment -ConfigMapName 'orders-config-r002' -ExpectedRevision 'R002'
```

After each rollout, fetch the Pod list again because the old `$podName` may no longer exist. Open port-forward sequentially to each serving Pod and compare revisions. Never reuse a connection to an old Pod to draw conclusions about new Pods.

```powershell
$podJson = kubectl --context $labContext -n config-choice-lab get pods -l app=orders-demo -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to retrieve rollout status.' }
$pods = $podJson | ConvertFrom-Json

$pods.items | ForEach-Object {
    [pscustomobject]@{
        Pod = $_.metadata.name
        Uid = $_.metadata.uid
        ExpectedRevision = $_.metadata.annotations.'config.example.com/revision'
        ConfigMap = $_.spec.volumes.configMap.name -join ','
    }
}
```

This table shows each Pod's template/references; it does not replace calling the endpoint. For a converged `r002` rollout, serving Pods must report `R002` from `/config-state`.

### 9.7. Reverting to Snapshot R001

```powershell
Set-LabDeployment -ConfigMapName 'orders-config-r001' -ExpectedRevision 'R001'
```

Keep both ConfigMaps throughout the test and re-verify every Pod's revision after the rollout. The controller may reuse the ReplicaSet corresponding to the historical template; the criterion is correct references and effective configuration, not always seeing a brand-new ReplicaSet name.

This exercise demonstrates switching references in a lab environment. It does not prove rolling back a revoked Secret or an application version that is no longer compatible with the database schema.

## 10. Automating Versioned Names and Triggering Rollouts

### 10.1. Kustomize with Content-Based Suffixes

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
configMapGenerator:
  - name: orders-config
    files:
      - application.yaml
```

This example is a dedicated deployment source structure: `deployment.yaml` references `orders-config` in standard volume fields, while Kustomize generates suffixed names and rewrites the corresponding references. Compare with [Kustomize generators](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

Inspect rendered manifests before deploying. Do not assume every string inside `application.yaml`, CRDs, or `spring.cloud.kubernetes.config.sources` is automatically rewritten like standard volume fields the tool knows about.

Hashed names aid content-based version identification, but do not by themselves prevent authorized users from editing data or automatically clean up old versions. Additional write rules and retention policies must be defined.

### 10.2. Helm Checksum Mutating the Pod Template

```yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: {{ include (print $.Template.BasePath "/configmap.yaml") . | sha256sum }}
```

This is a Helm template, not plain YAML to pass directly to kubectl. When the checksum changes, the Pod template changes and can trigger a rollout; see [Helm chart tips](https://helm.sh/docs/howto/charts_tips_and_tricks/).

If the ConfigMap keeps the same mutable name, the checksum does not turn the old content into a snapshot. Running Pods may receive the new file before being replaced; rolling back the template must also ensure the source content is restored properly.

With GitOps, all reference changes must be reflected in the managing source. Direct cluster-only edits may be overwritten during reconciliation; know which actor holds desired state before troubleshooting.

## 11. Retaining and Cleaning Up Old Resources by Consumer

Old versions should not be deleted merely because the primary Deployment finished rolling out. Canary Pods, ReplicaSets retained for rollback, running Jobs, or CronJobs spawning Pods from older templates may still exist.

The cleanup workflow should verify:

- Which workloads or API-source configurations still reference that version.
- The agreed rollback window and which releases remain supported.
- Whether images, Secrets/credentials, and external data remain rollback-compatible.
- Which GitOps/prune controllers or owner references might delete objects unintentionally.
- Which deployment evidence must be retained without storing Secret values.

Scanning volume/env references finds standard Kubernetes consumers, but may miss source names inside application configs read via the API. Never treat a query finding zero Pod references as sufficient to delete every matching labeled resource.

Retaining historical ReplicaSets does not mean Kubernetes automatically retains the ConfigMaps/Secrets referenced by those ReplicaSets. Manage the lifecycle of both resource classes under one coordinated plan.

## 12. Verification by Chosen Strategy

| Strategy | Minimum required evidence | Signs of incompleteness |
| --- | --- | --- |
| In-place + refresh | Source revision, data delivered to client, effective values per replica | Only API write success or watcher notification sent |
| In-place + rollout | Known-good source content, new template/Pods, effective configuration | New Pods reading wrong source or source still being mutated mid-rollout |
| Versioned name + rollout | New source exists, references match, Pods apply the right revision | New object created while consumers remain pinned to old version |
| Versioned canary | Cohorts isolated by source with separate measurements | Old Pods still watching the same modified mutable source |
| Rollback | Old reference set still usable and every replica converged | Only image/template rolled back while source or credentials already differ |

If measuring convergence time, separate timestamps for API save, data distribution, refresh/startup completion, and business behavior confirmation. Per-step latency helps select the right improvement mechanism.

Self-contained example: across 12 replicas, one refresh succeeds on 11 Pods while one Pod retains the old revision. Marking the entire update successful just because most requests succeed hides a heterogeneous state. You need criteria to remediate the remaining replica or intentionally remove it from service per design.

## 13. Decision Scenarios

**Scenario A — changing a display threshold.** The application already has dynamic configuration snapshots, value validation, and per-Pod revision telemetry. Both threshold values are compatible with the same image and the team accepts the convergence window. In-place updates are a verifiable option, provided consumer scope and rollback are clear.

**Scenario B — changing a backend URL and client initialization.** The client is constructed once with no mechanism to swap it mid-flight. Creating a new snapshot and rolling out controls when new clients are created; timeouts, readiness, and compatibility between old/new Pods are still required.

**Scenario C — changing config schema alongside the image.** Two images expect different keys and require a canary. Pin each cohort to its appropriate versioned resource and record the release bundle. Editing a single shared source watched by both cohorts can break canary isolation.

**Scenario D — rotating a compromised credential.** The goal is putting the new credential into active use and blocking the old one, not merely reverting a Secret name. Provisioning, distribution, verification, and revocation order must be coordinated with the external authentication system.

These scenarios show no single strategy fits every property. You can separate dynamic stable-name configuration from release-bound configuration; draw the boundary based on ownership, lifecycle, and compatibility.

## 14. Self-Check

- Does editing a ConfigMap automatically trigger a Deployment rollout? **No, unless another component mutates the Pod template.**
- Does creating `orders-config-r003` make an application pinned to `r002` switch sources? **No; references or selectors must be updated per design.**
- Once a mounted file shows R002, are Spring beans definitely using R002? **No; re-reading, binding, or bean recreation steps still remain.**
- Does a version-suffixed name guarantee data cannot be edited? **Not yet; data immutability and appropriate write permissions/workflows are needed.**
- Does rolling back an image restore an old mutable ConfigMap? **No; the configuration source must be handled separately.**
- If an old Secret still exists, are the old credentials guaranteed to work? **No; the state of the credential-accepting system also matters.**
- Is Configuration Watcher needed if configuration only changes during rollouts? **Not by default; add it only when a designed and verified dynamic update mechanism is required.**

Every decision should document four things: which source is edited or created, who switches consumers to that source, how effective values are verified, and the conditions for returning to a known-good version.
