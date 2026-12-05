# Evidence-Collection Procedure and Creating a Minimal Reproducer

In the **Troubleshooting** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson guides you through turning a vague report like "service not found", "ConfigMap didn't update", or "Pod occasionally fails" into a testable incident record and a scenario another person can re-run.

This procedure applies to `DiscoveryClient`, ConfigMaps, Secrets, Spring Cloud LoadBalancer, Configuration Watcher, RBAC, and Pod health. You do not need to enable every feature to investigate one fault; keep only the components participating in the failing path.

After this lesson, you can:

- Record symptoms, scope, and timestamps without mixing them with hypotheses.
- Collect Kubernetes state and Spring state from the exact Pod/container.
- Choose a test that can rule out or support a single hypothesis.
- Minimize the application and manifests while preserving the exact failure signature.
- Package a sanitized reproducer with failure steps, controls, and recovery.

## 1. Start with a Testable Question

A good description has four parts: **trigger, expected, actual, and scope**.

| Insufficient description | Actionable description |
| --- | --- |
| Discovery is broken | After backend B becomes NotReady, caller C still picks B's IP on new requests past the observation window |
| ConfigMap doesn't load | When Pod P starts with ServiceAccount S, the app cannot read ConfigMap X in namespace N and logs show 403 |
| Refresh doesn't work | After source changes from r1 to r2 and POST refresh hits Pod A, Environment is r2 yet the handler bean still uses r1 |
| API server is slow | Over window T, API reads from the caller show measured latency/errors; the control business path is checked separately |

Keep three types of statements separate in your notes:

- **Observation:** data directly captured, with source and timestamp.
- **Hypothesis:** explanation currently under test.
- **Conclusion:** explanation supported by controlled evidence within a defined scope.

For example:

```text
Observation: logs of Pod UID P1 record 403 when listing configmaps in namespace learning.
Hypothesis: the Pod's ServiceAccount lacks list permission in this namespace.
Check: cross-check identity, RoleBinding, and permissions of that exact ServiceAccount.
Expected conclusion: adding only the scoped binding lets a fresh startup read the source.
```

Do not turn "saw 403" into "library has an RBAC bug" before checking the actual verb, resource, namespace, and identity.

## 2. Prepare a Short Incident Record

Record these fields before altering the failing state:

| Group | Required details |
| --- | --- |
| Identification | Case ID, recorder, cluster context, and namespace |
| Symptom | Triggering request/operation, expected, and actual |
| Timing | UTC start/end window, frequency, last known good time |
| Scope | All Pods or one Pod, one namespace or multiple namespaces |
| Versions | Resolved Java, Spring Boot, Spring Cloud BOM, Spring Cloud Kubernetes, Kubernetes client |
| Artifacts | Commit/release ID, running image, and digest/`imageID` |
| Configuration | Profiles, loading path, source names, namespaces, and non-sensitive revision |
| Permissions | ServiceAccount and relevant Role/RoleBindings |
| Latest changes | Image, ConfigMap, Secret references, permissions, selectors, Watcher, or probes |
| Reproducibility | Always reproduces or observed rate over recorded attempts |
| Mitigation | Temporary mitigations applied and before/after status |

Declared BOM versions and actually resolved versions can differ due to overrides or other dependencies. The record needs both build metadata and the running artifact; do not infer library versions from an image tag.

In a Maven project build environment, you can pull relevant resolved dependencies with:

```powershell
java -version
.\mvnw.cmd dependency:tree '-Dincludes=org.springframework.boot:*,org.springframework.cloud:*,io.fabric8:*,io.kubernetes:*'
```

This is an example for someone preparing a reproducer. With other build tools, capture the equivalent dependency resolution report rather than merely copying declared dependencies.

Specify whether the client is Fabric8, the Kubernetes Java Client, or `DiscoveryClient` via an intermediary server. Switching client types can alter lookup/cache/watch behavior and break parity in comparisons.

## 3. Collect Evidence Before Destroying the Failing State

Restarting, refreshing, changing permissions, or editing ConfigMaps can make symptoms vanish. When urgent service recovery is needed, prioritize reducing impact while recording at minimum the Pod UID, timestamps, logs, and actions taken.

An investigation cycle can follow this flow:

```mermaid
flowchart TD
    A["Describe symptom"] --> B["Pin Pod, timestamp, and versions"]
    B --> C["Collect required state and logs"]
    C --> D["Pick one hypothesis"]
    D --> E["Run one controlled test"]
    E --> F{"Still shows exact failure signature?"}
    F -->|Yes| G["Minimize further"]
    F -->|No| H["Restore removed part and record outcome"]
    G --> I["Reproducer with clear inputs and criteria"]
    H --> D
```

Keep collection bounded by Pod, time window, and resource type. Do not begin by exporting every Secret, the entire container environment, or all cluster logs.

### 3.1. Pin the Exact Cluster and Pod

Command examples use PowerShell; substitute values from your target environment:

```powershell
$ns = 'learning'
$podName = 'POD_NAME_TO_INVESTIGATE'
$containerName = 'app'

(Get-Date).ToUniversalTime().ToString('o')
kubectl config current-context
kubectl -n $ns get pod $podName -o wide
kubectl -n $ns get pod $podName -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,SA:.spec.serviceAccountName,NODE:.spec.nodeName,IMAGE:.spec.containers[*].image,IMAGEID:.status.containerStatuses[*].imageID,RESTARTS:.status.containerStatuses[*].restartCount'
```

If the Pod has multiple containers, correlate array entries in custom columns by container name. Never mix sidecar logs with application errors and assume both came from the same process.

A Pod name can appear across multiple notes, yet Pod UID identifies the exact observed object. A new Pod after rollout is not the previous run simply because app name and labels match.

### 3.2. Collect Logs Within a Time Window

```powershell
kubectl -n $ns logs $podName -c $containerName --since=15m --timestamps=true --tail=1000
```

If you already have a concrete UTC timestamp, use `--since-time` with RFC 3339 instead of `--since`:

```powershell
$sinceUtc = 'CHOSEN_RFC3339_UTC_TIMESTAMP'
kubectl -n $ns logs $podName -c $containerName --since-time=$sinceUtc --timestamps=true --tail=1000
```

Replace the placeholder with a real value, such as `2026-11-25T03:00:00Z`. Do not pass both time filters in the same command.

If the container restarted and previous logs remain:

```powershell
kubectl -n $ns logs $podName -c $containerName --previous --timestamps=true --tail=1000
```

`--previous` is not a full archive of every run. Logs and events have retention limits; empty output does not prove no error ever occurred. Options are documented in [kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/).

Keep the full exception cause chain plus a few lines before and after the failing operation. Grepping only `ERROR` lines often strips out the service ID, namespace, retry count, or root cause.

### 3.3. Inspect Container Status and Events for the Exact Object

```powershell
kubectl -n $ns describe pod $podName

$podUid = kubectl -n $ns get pod $podName -o jsonpath='{.metadata.uid}'
kubectl -n $ns get events --field-selector "involvedObject.uid=$podUid" --sort-by=.metadata.creationTimestamp
```

`describe` may include configuration values or internal details; review before placing into shared bundles.

Separate failure layers:

| Evidence | Investigation direction |
| --- | --- |
| `ImagePullBackOff` | Artifact/registry before investigating Spring logic |
| Mount/source-reference failure | Pod config and resources supplied by kubelet |
| Container starts then exits | Exit reason, startup logs, and exceptions |
| Pod Running but NotReady | Probes, app status, and serving conditions |
| 403 in Kubernetes client logs | API request identity and permissions |
| Business HTTP errors while Pod Ready | Real handler path; probes may not cover that condition |

The [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) guide helps distinguish status details, logs, and inspection methods when images lack shell tools.

A newly launched debug Pod does not automatically share the failing Pod's ServiceAccount, NetworkPolicy labels, DNS, or network path. Results from that environment serve as a control, not an automatic substitute for evidence from the original Pod.

## 4. Gather Evidence Along the Failing Integration Path

### 4.1. ConfigMaps and Secrets: Trace from Source to Behavior

Connect the chain:

```text
Kubernetes resource
→ API/env/volume loading path
→ PropertySource and Environment
→ bound bean or retained value
→ business request on the exact Pod
```

| What to establish | Appropriate evidence |
| --- | --- |
| Does the source exist in the right place? | Metadata, name, and namespace |
| Can the Pod read the source? | API logs and ServiceAccount permissions |
| Does data generate the right key? | Abbreviated non-sensitive structure/keys |
| Which source wins? | `PropertySource`/origin of the specific key |
| Did updates apply? | Revision in `Environment`, beans, and handler output |
| Do replicas agree? | Same check run on each Pod |

Do not treat a new value in the Kubernetes API ConfigMap as proof beans changed. Nor treat an updated mounted file as proof Spring re-read it.

Where Actuator already has a protected diagnostic channel, inspect `/actuator/env/<property>` and `/actuator/configprops`. Values may be masked; masked strings do not mean properties are missing. Never enable unsanitized display of all values just to inspect one key. See [Actuator endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

If the same key arrives via env, CLI, JVM, or another import, record the effective winning source rather than comparing only two ConfigMaps. Source precedence is explained in [Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

For Secrets, prefer synthetic values of matching format in the reproducer. Keep required key names and reference relationships; never use real tokens or passwords as test data.

### 4.2. DiscoveryClient and LoadBalancer: Compare Three Distinct Sets

The three sets to compare are:

1. Backends Kubernetes marks eligible to serve traffic.
2. Instances returned by `DiscoveryClient`/supplier.
3. Backends actually receiving requests.

Example:

```powershell
$serviceName = 'inventory'
kubectl -n $ns get service $serviceName -o yaml
kubectl -n $ns get endpointslice -l "kubernetes.io/service-name=$serviceName" -o yaml
```

Inspect selectors, `port`/`targetPort`, namespace, and endpoint conditions. An address appearing in an EndpointSlice does not mean it counts as Ready. See [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

In the application, observe service ID, host, port, and request outcomes at the same timestamp. Record `POD`/`SERVICE` mode, which HTTP client is wired with LoadBalancer, caching, and retries in use.

Getting the right instance list does not prove requests reached the right backend. Conversely, a successful request via DNS/Service does not prove Spring's `DiscoveryClient` is updating. Scope and lookup rules are described in [DiscoveryClient 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

### 4.3. Configuration Watcher: Trace the Entire Notification Chain

Capture individual milestones:

```text
Source changes
→ Watcher receives event
→ source passes filter rules
→ target application/instances resolved
→ HTTP or Bus message sent
→ application reloads data
→ beans and behavior hold new revision
```

Evidence is needed on both the controller and the target application. Record namespaces, relevant labels/annotations, Watcher version, HTTP/Bus mode, management port/path, and each Pod receiving the update.

"Watcher sent POST" does not prove every replica applied it. With mounts, compare when the new file landed against when refresh ran; with API loading, check source-reload errors. See [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

### 4.4. RBAC: Use the Exact Identity and Request

Example checking a ServiceAccount:

```powershell
kubectl auth can-i get configmaps/sample-config -n learning --as=system:serviceaccount:learning:sample-reader
kubectl auth can-i list configmaps -n learning --as=system:serviceaccount:learning:sample-reader
```

The account running `kubectl` must be allowed to impersonate that identity. An impersonation error does not answer what the application is allowed to do. If real permissions rely on groups, checks must also include relevant groups and matching impersonation rights.

Preserve the verb, resource, and namespace from the original error. `get` on one name does not prove `list`/`watch` permissions exist. Conversely, an allowed check does not prove TLS, token mounts, or network paths work. See [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

## 5. Build a Timeline and Hypothesis Table

### 5.1. A Concise Timeline Beats a Wall of Logs

| Milestone | Observation | Evidence source |
| --- | --- | --- |
| T0 | New release deployed | Release ID and Pod template |
| T1 | Pod UID P1 starts under SA S | Pod metadata |
| T2 | ConfigMap read request denied | Timestamped log and root error |
| T3 | Container run terminates | Container status/logs |
| T4 | Binding added in test environment | Command/manifest and action timestamp |
| T5 | New Pod reads marker | Logs and demo endpoint |

This table is an illustrative template. Use real timestamps from your active incident and note potential clock skew. Never treat line ordering across two independent log streams as sole proof of happens-before causality.

### 5.2. Each Test Must Answer One Question

| Hypothesis | Existing evidence | Targeted test | What weakens the hypothesis |
| --- | --- | --- | --- |
| Missing source read permission | 403 in right namespace | Add only needed permission in lab and start same image | Fails with same error even after permission confirmed |
| Wrong namespace | Logs/metadata show different namespace than expected | Keep data and image, fix exact namespace | Requests already targeted right namespace from start |
| Overridden by env | Same key present in system environment | Remove only the env override in lab | Effective value still comes from another source |
| Stale instances | Requests hit removed backend | Compare endpoints, discovery, and targets over time | Real call path does not use the inspected supplier |
| Refresh arrives before new data | Notification precedes file update | Re-read after source confirmed updated | Bean stays old because it lacks proper refresh lifecycle |

Do not change namespace, BOM, client, and RBAC all at once and then pick one as the root cause. When multiple changes are needed to restore service, record them as mitigation steps; isolate root-cause proof separately once a test environment is available.

## 6. Define the Failure Signature Before Minimizing

The minimal scenario must preserve **the exact failure signature under study**, not merely a generic "fails to run" state.

Example criteria for an RBAC case:

```text
Preserves fault S:
- Right image and source-loading configuration.
- Application starts under the test ServiceAccount.
- Kubernetes API denies reading configmaps in the pinned namespace with 403.
- Root exception causes startup failure.

Does not count as S:
- ImagePullBackOff.
- Invalid YAML.
- Missing starter handling kubernetes:.
- Missing ConfigMap leading to another cause.
- Java failing to run due to version mismatch.
```

For distributed faults, criteria also require replica counts, action sequence, time windows, cache/retry settings, and network conditions. Shrinking to one Pod can erase the very bug that only appears when replicas diverge in state.

A shorter scenario that drops the triggering condition is not a better reproducer.

## 7. Controlled Minimization

### 7.1. Preserve the Original, Minimize in a Test Environment

From the evidence-captured state, create a dedicated test project/namespace. Keep versions, client type, and loading path constant for the first pass. Use synthetic data preserving required structure.

A practical minimization sequence:

1. Replace business payloads with one non-sensitive marker.
2. Remove UI, databases, and integrations off the triggering path.
3. Remove dependencies not participating in the failure.
4. Remove controllers/services unneeded to trigger or observe.
5. Remove Kubernetes resources outside the relationship under test.
6. Trim configuration while keeping values affecting namespace, identity, profiles, and timing.
7. Lock down one short command or action sequence with clear expected/actual results.

After each removal, re-run against the same criterion S. If the fault disappears or turns into another cause, restore what you just removed and record the finding.

For large projects, remove component groups to isolate faster, then minimize inside the retained group. Do not treat a fault disappearing after removing a group as proof every item in that group is required.

### 7.2. Preserve Timing and State Conditions When They Matter

| Fault to reproduce | What must not be removed too early |
| --- | --- |
| One Pod refreshes, another stays unchanged | At least two replicas and per-Pod query steps |
| Lookup falls back to stale state on API errors | Warm-up, fault injection, endpoint change, and recovery sequence |
| Mounted files update slowly | Actual mount path and source-reload timing |
| Rollout race | Coexistence of old/new revisions and routing rules |
| Port-selection bug | Service with the same port set as trigger condition |
| Cross-namespace RBAC | Namespace relationship across Pod, source, and binding |

When reproduction rate changes, record both attempt count and observation window. "No failure in one run" is a single observation, not proof disproving an intermittent bug.

### 7.3. Keep the Call Path Faithful to the Failing Path

If the bug is in the Spring Cloud LoadBalancer path, a direct HTTP call to a Pod only checks the backend; it does not reproduce instance lookup/selection.

If the bug is API permissions, reading mounted files does not test the same application permissions. If the bug is in Watcher, a successful manual refresh verifies only the application-apply step, not detection/notification.

The minimal scenario must preserve the exact path under study, even while control paths remain useful for ruling out causes.

## 8. Complete Example: Reproducing a ConfigMap Read Permission Error

This example is a simulated scenario for learning the methodology, not a finding about a live project.

**Question:** With the exact same image and ConfigMap data, does adding the right RoleBinding eliminate the 403 error when reading the source?

**Primary manipulated variable:** Binding granting ConfigMap read permissions to the test ServiceAccount.

**Held constant:** Image, namespace, source name, marker content, loading mechanism, and fresh startup mode.

### 8.1. Version Baseline and Dependencies

The example uses Java 21, Spring Boot 3.5, Spring Cloud 2025.0, and Spring Cloud Kubernetes 3.3 as an illustrative baseline. Record resolved patch/BOM versions in the reproducer. When investigating a version-specific bug, lock that exact version before trying upgrades.

In a Spring Boot project with compatible dependency management, you only need:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

No database, `DiscoveryClient`, LoadBalancer, Watcher, or Kubernetes Service is needed to reproduce a startup config-read permission case.

### 8.2. Application Code

Place the following class in `ConfigEvidenceApplication.java`:

```java
package vn.example.evidence;

import java.util.Map;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
public class ConfigEvidenceApplication {
    private final Environment environment;

    public ConfigEvidenceApplication(Environment environment) {
        this.environment = environment;
    }

    public static void main(String[] args) {
        SpringApplication.run(ConfigEvidenceApplication.class, args);
    }

    @Bean
    ApplicationRunner verifyMarker(Environment env) {
        return args -> System.out.println(
                "demo.marker=" + env.getRequiredProperty("demo.marker"));
    }

    @GetMapping("/lab/marker")
    public Map<String, String> marker() {
        return Map.of(
                "marker", environment.getRequiredProperty("demo.marker"));
    }
}
```

Only one synthetic key `demo.marker` is printed/read. Never substitute real Secret values in this verification exercise.

### 8.3. Packaged Configuration

```yaml
spring:
  application:
    name: config-evidence
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        name: evidence-config
        namespace: sck-evidence-lab
        include-profile-specific-sources: false
        fail-fast: true
        retry:
          enabled: false
      secrets:
        enabled: false
      reload:
        enabled: false

server:
  port: 8080
```

Config Data is the sole loading path in this example. Do not add legacy bootstrap alongside it. Loading-path selection is documented in [PropertySource implementations 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

`fail-fast` surfaces source-loading failures at startup; `getRequiredProperty` additionally catches missing demo keys. These two check different conditions.

Build one immutable image containing this exact code and config. Use the same immutable tag or digest across all A/B/A runs; do not rebuild between runs or you introduce another changing variable.

### 8.4. Manifest A: Source Exists, Read Binding Absent

Save the following manifest as `repro-base.yaml` in the lab project. Replace `IMAGE_REPRO_DA_BUILD` with the image just prepared.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-evidence-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: evidence-reader
  namespace: sck-evidence-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: evidence-config
  namespace: sck-evidence-lab
data:
  demo.marker: "repro-ok"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-evidence
  namespace: sck-evidence-lab
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: config-evidence
  template:
    metadata:
      labels:
        app: config-evidence
    spec:
      serviceAccountName: evidence-reader
      containers:
        - name: app
          image: IMAGE_REPRO_DA_BUILD
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /lab/marker
              port: http
            periodSeconds: 5
```

`Recreate` is chosen to simplify single-replica testing in the lab namespace. This is not a recommended strategy for production services needing availability during rollouts.

Initial precondition: this ServiceAccount must not hold source read permissions via any other binding. If the cluster grants inherited/global rights to the test identity, merely omitting a RoleBinding in the manifest will not induce the error. Never modify cluster-wide permissions to force an error; choose an appropriate test environment/identity.

### 8.5. Run A: Capture Failure Evidence

```powershell
kubectl apply -f .\repro-base.yaml
kubectl -n sck-evidence-lab get configmap evidence-config -o yaml
kubectl -n sck-evidence-lab get pods -l app=config-evidence -o wide
```

Wait for the app to attempt startup, then select the Pod explicitly:

```powershell
$reproPod = 'SELECTED_POD_A_NAME'
kubectl -n sck-evidence-lab get pod $reproPod -o jsonpath='{.metadata.uid}'
kubectl -n sck-evidence-lab get pod $reproPod -o jsonpath='{.spec.serviceAccountName}'
kubectl -n sck-evidence-lab logs $reproPod -c app --timestamps=true --tail=200
```

If previous container logs are needed:

```powershell
kubectl -n sck-evidence-lab logs $reproPod -c app --previous --timestamps=true --tail=200
```

The evidence to look for is a 403 error reading `configmaps` in `sck-evidence-lab` as identity `evidence-reader`. Exact log wording can vary by client, yet resource, namespace, principal, and cause must align.

Reading the ConfigMap via `kubectl` only confirms the operator's account permissions. Cross-check when impersonation is allowed:

```powershell
kubectl auth can-i get configmaps/evidence-config -n sck-evidence-lab --as=system:serviceaccount:sck-evidence-lab:evidence-reader
kubectl auth can-i list configmaps -n sck-evidence-lab --as=system:serviceaccount:sck-evidence-lab:evidence-reader
```

If reality shows `ImagePullBackOff`, import failure, or missing marker from another cause, mark **S not reproduced**. Do not count the run as a match merely because the Pod is NotReady.

### 8.6. Manifest B: Add Only Required Permissions

Save as `repro-access.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: evidence-config-reader
  namespace: sck-evidence-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: evidence-config-reader
  namespace: sck-evidence-lab
subjects:
  - kind: ServiceAccount
    name: evidence-reader
    namespace: sck-evidence-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: evidence-config-reader
```

The Role grants read access inside the lab namespace; it grants no source write access, Secret reads, or cluster-wide permissions. `list` supports client read paths issuing collection queries. Determine actual verbs from evidence rather than granting `cluster-admin`. [Spring Cloud Kubernetes ServiceAccounts and permissions](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/security-service-accounts.html) lists permissions by feature.

Save Run A evidence before proceeding:

```powershell
kubectl apply -f .\repro-access.yaml
kubectl -n sck-evidence-lab rollout restart deployment/config-evidence
kubectl -n sck-evidence-lab rollout status deployment/config-evidence --timeout=180s
kubectl -n sck-evidence-lab get pods -l app=config-evidence -o wide
```

Select the new Pod after rollout completes and inspect logs. Expect `demo.marker=repro-ok`, Pod Ready, and the exact same image as Run A.

Open port-forward to the exact new Pod:

```powershell
$reproPod = 'SELECTED_POD_B_NAME'
kubectl -n sck-evidence-lab port-forward pod/$reproPod 18080:8080
```

In another terminal:

```powershell
Invoke-RestMethod 'http://127.0.0.1:18080/lab/marker'
```

Expected response:

```json
{
  "marker": "repro-ok"
}
```

### 8.7. Second Run A: Verify Causality

Stop port-forward, keep the image and ConfigMap unchanged, delete the lab binding, and trigger a fresh startup:

```powershell
kubectl -n sck-evidence-lab delete rolebinding evidence-config-reader
kubectl -n sck-evidence-lab rollout restart deployment/config-evidence
kubectl -n sck-evidence-lab get pods -l app=config-evidence -o wide
```

Pick the new Pod and collect logs as in Run A. Expect the 403 error with the same resource/namespace/principal to return. The Role still existing without a matching binding does not grant permissions to the ServiceAccount.

A fresh startup is performed on every state transition to test the exact same startup loading path. Do not expect an already-loaded running app to lose its marker immediately when the binding is deleted.

Expected result table:

| Run | Binding | Image/data | Outcome to verify |
| --- | --- | --- | --- |
| A1 | No effective matching permission | Unchanged | 403 reading ConfigMap |
| B | Read binding in right namespace | Unchanged | Starts cleanly, marker matches |
| A2 | Test binding removed | Unchanged | 403 with same cause returns |

A/B/A strengthens conclusions about the relationship between read permissions and the error in the example. It does not prove every configuration failure in a system shares the same cause, nor does it prove a library bug.

### 8.8. Restore or Clean Up the Lab

To leave the lab in a working state, re-apply `repro-access.yaml`, restart, and verify the marker as in Run B.

If the namespace was created solely for this exercise and holds no resources to keep, stop port-forward and clean up:

```powershell
kubectl -n sck-evidence-lab get deployment,configmap,serviceaccount,role,rolebinding
kubectl delete namespace sck-evidence-lab
```

If using a shared namespace, remove only the example's resources per environment procedure. Never delete a shared namespace.

## 9. Package the Reproducer So Others Can Run It

A shareable structure might include:

```text
repro/
  README.md
  pom.xml
  src/main/java/...
  src/main/resources/application.yaml
  manifests/repro-base.yaml
  manifests/repro-access.yaml
  evidence/environment.txt
  evidence/timeline.txt
  evidence/failing-log-redacted.txt
  evidence/control-result.txt
```

This is a sample reproducer structure; it does not mean bringing an entire business repository into the shared bundle.

The README should answer:

1. What does the scenario test, and which failure signature does it preserve?
2. Which Java, dependency, image, and Kubernetes environment versions are needed?
3. What permissions do the operator and application require?
4. Which placeholders must be filled, how to build, and how to load the image into the cluster?
5. Commands to create initial state, trigger the fault, and collect results?
6. Concrete expected/actual outputs, including an original failure example?
7. Which exact variable does the control step change?
8. How to restore and clean up resources?
9. Which conditions invalidate a test run?
10. Which parts remain hypotheses or have not yet reproduced consistently?

Provide copy-pasteable commands, stating clearly which terminal holds `port-forward` and which runs control commands. Placeholders must be marked clearly; never use illustrative registry/image names as if they were real prebuilt artifacts.

### 9.1. Scrub Sensitive Data While Preserving Fault Relationships

Remove or replace with synthetic data:

- Tokens, kubeconfig credentials, passwords, private keys, and Secret payloads.
- Authorization headers, session cookies, and connection strings with credentials.
- Customer data or unnecessary business request payloads.
- Internal hostnames/addresses not needed to reproduce.

Preserve or consistently substitute key relationships:

| Relationship | What must be preserved |
| --- | --- |
| Namespace | Pod, source, and RoleBinding preserve same/different-namespace semantics |
| Source name | ConfigMap/Secret name and config references still match trigger conditions |
| Labels/selectors | Source, Service, or Watcher selection semantics stay intact |
| Config keys | Preserve names/types/structure needed for binding and precedence |
| Identity | ServiceAccount and binding subject keep the same relationship as the incident |
| Operation order | Warm-up, update, fault, and recovery stay in the required order |

A name-based regex/filter can lose its trigger condition if renamed carelessly. After sanitizing data, re-verify the shared bundle still preserves signature S in a test environment. Never publish a shared bundle solely because the internal original reproduced.

### 9.2. Separate Investigation Exports from Apply-Ready Manifests

Live status exports contain UIDs, status blocks, managed fields, and sensitive data; reproducer manifests must be clean, intentional inputs.

Never blindly re-apply a production export into a test namespace without reviewing owner references, volumes, permissions, external addresses, and background jobs. The goal is a self-contained environment that can be created and torn down with zero side paths affecting live systems.

## 10. Criteria for a Passing Reproducer

| Criterion | How to check |
| --- | --- |
| Exact fault | Signature S and root cause match what needs investigating |
| Complete inputs | Versions, config, manifests, and action sequence stated clearly |
| Self-contained | Does not rely on real Secrets or undocumented hidden state |
| Scoped | Namespace, permissions, and impacted resources are explicit |
| Controlled | One targeted change alters outcome as predicted |
| Repeatable | Attempt count, outcomes, and reset steps recorded |
| Observable | Operator knows which logs/states to inspect for evaluation |
| Recoverable | Steps exist to reset resources to known state or clean up lab |
| Not over-trimmed | Retains replica counts, timing, caches, and fault conditions |
| Bounded | Clearly marks unknowns; does not extrapolate from one run |

For flaky failures, report reproduction rate and conditions instead of claiming "always reproduces." A small test may still lack the exact concurrency, load, or network state of the production system.

For configuration-explained issues, a reproducer remains valuable to verify fixes and prevent regressions. When suspecting a library bug, check docs/issues for that exact version and test version changes as an independent variable after locking down the original reproducer.

## 11. Final Report Template

```text
Title: Startup denied reading ConfigMap under test ServiceAccount

Symptoms:
- Application fails to start.
- Root exception is 403 reading configmaps in the pinned namespace.

Environment:
- Actual Java/Boot/Cloud/Kubernetes client versions.
- Image digest, namespace, and ServiceAccount.
- Config Data, evidence-config source, fail-fast enabled.

Evidence:
- Pod UID and image metadata for each run.
- A1/A2 logs showing identical principal/resource/namespace and root error.
- Run B reads marker repro-ok.
- Operation timeline and matching permission checks.

Reproduction:
- Create base resources without binding.
- Capture fault A1.
- Add read binding, fresh startup, confirm B.
- Delete binding, fresh startup, confirm A2.

Conclusion:
- Within the example scope, read permission granted via the binding is the discriminating factor.
- Remediation grants required read permissions in the source namespace.

Limitations:
- Not representative of all ConfigMap failures or all client versions.
- Must state untested conditions/repetitions from the real incident.

Recovery:
- Restore the binding and check marker, or clean up the dedicated lab namespace.
```

Fill in genuinely collected data; never copy expected outcomes as observed results. "Expected to see" and "actually observed" evidence must be clearly separated in every report.

## 12. When Can You Close an Investigation?

You can close a case once the failing behavior, trigger conditions, blast radius, and verified remediation per system criteria are established. If gaps remain, state clearly what is known and which next test answers the remaining question.

A useful outcome connects:

**Specific symptom → evidence from exact object/timestamp → testable hypothesis → fault-preserving reproducer → controlled verification and recovery.**

This chain separates permission errors, config-loading paths, discovery, bean lifecycles, and update coordination. It also helps choose only the Spring Cloud Kubernetes features genuinely needed for deployment rather than adding new components to mask an unexplained cause.
