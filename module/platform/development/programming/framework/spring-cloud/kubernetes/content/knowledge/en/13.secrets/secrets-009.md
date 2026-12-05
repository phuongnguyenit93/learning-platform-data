# Secret Update Behavior When Using Volumes or Environment Variables

In the **Secret** chapter of the **SPRING_CLOUD_KUBERNETES** module, an important operational question is: after updating a Secret, is the running Spring application already using the new credential?

The answer depends on how the Secret is delivered into the container and how the application retains values in memory. Environment variables, volume files, configuration beans, and clients connecting to external systems have different lifecycles.

This lesson focuses on update behavior and how to verify it. You will compare three ways of consuming the same Secret, then choose between rollout and refresh for a Spring Cloud Kubernetes application.

## 1. Distinguishing Four Milestones of a Credential Change

Consider a token for calling a partner service rotated from value set `r1` to `r2`:

| Milestone | What Just Happened | What Cannot Yet Be Concluded |
| --- | --- | --- |
| A | Kubernetes API accepted the Secret update | Every container has received the new value |
| B | Secret file on one Pod's volume changed | Spring beans have been rebound |
| C | Application or client switched to the new credential | All replicas have completed switching |
| D | All required instances successfully used the new credential | Old credential has been safely revoked, unless verified at the issuer |

In practice, one replica can be at milestone B while another is still before milestone B. The HTTP success code from the Secret update command only confirms milestone A.

```mermaid
flowchart TD
    A["Update Secret"] --> E["Environment variable source"]
    A --> V["Directory volume source"]
    E --> E1["Running container environment retains old value"]
    E1 --> E2["Controlled Pod replacement to get new value"]
    V --> V1["kubelet delivers new data to volume after delay"]
    V1 --> V2["Application reopens file or reloads configuration"]
    E2 --> C["Client uses new credential"]
    V2 --> C
    C --> D["Verify across all replicas"]
```

This analysis applies to the native Kubernetes Secret flow in this lesson. If using a CSI driver or an external credential provider, you must also consider that component's synchronization and rotation mechanisms.

## 2. Comparing Update Behavior

| Consumption Method | When the Secret Changes, What Does the Running Container See? | Step Usually Required |
| --- | --- | --- |
| `env[].valueFrom.secretKeyRef` | Environment variables granted to the container do not change automatically | Rollout to create new Pods |
| `envFrom.secretRef` | Same limitation for the running container's environment | Rollout to create new Pods |
| Mount Secret as a directory | Files may update after a delay | Application re-reads or reloads configuration |
| Mount a single file with `subPath` | Existing mount does not receive automatic updates from the Secret | Replace Pod or change mount design |
| Copy Secret file elsewhere at startup | The copy does not update automatically with the original file | Re-run copy step or dedicated sync mechanism |
| Read file once and cache in client | Source file may be new while client keeps the old value | Recreate or update client by design |

Kubernetes explicitly notes that environment variables from Secrets do not reflect updates in running containers. This is not a bug in Spring or `@Value`. [Secrets used via environment variables](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/#define-container-environment-variables-using-secret-data).

### Environment Variables Are Data Supplied at Container Creation

Suppose a container has the configuration:

```yaml
env:
  - name: PARTNER_TOKEN
    valueFrom:
      secretKeyRef:
        name: integration-credential
        key: token
```

When the container runs, the Java process receives `PARTNER_TOKEN`. Changing the `token` key in the Secret object does not modify that process's environment.

Running `kubectl exec` to open a new shell inside that same container is also not a mechanism to re-inject Secrets. Restarting the JVM under a supervisor holding the old environment can continue passing the old value to the new JVM.

A container recreated by Kubernetes has the opportunity to receive new configuration at creation time. In Deployment operations, using a rollout to create new Pods is an intentional, trackable approach; do not wait for crashes or liveness probes to trigger restarts.

### Directory Volumes Have Propagation Delay

Kubernetes updates Secret volume files with eventual consistency. Delay depends on the kubelet sync period and change-detection/caching mechanisms. `subPath` mounts are an exception that do not receive automatic updates. [Secret volume update mechanism](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod).

Therefore, do not assume “after exactly 5 seconds every Pod must change.” For an operational target, measure propagation time on your cluster and set timeouts based on real observations. Failing on a single read done too early does not prove the mount is broken.

## 3. Experiment: Observing Three Reading Methods in the Same Pod

The experiment uses a utility container to separate Kubernetes behavior from Spring binding behavior. You need a cluster running Linux containers, `kubectl` pointing to the lab environment, and permission to create Namespaces, Secrets, and Deployments.

Use dummy values only. The `revision` key is a public version identifier allowing you to observe changes without outputting the token. The YAML files below are files the learner creates for practice.

### 3.1. Creating the Namespace and Initial Secret

File `namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: secret-update-lab
```

File `credential.yaml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: integration-credential
  namespace: secret-update-lab
type: Opaque
stringData:
  token: "DEMO_ONLY_TOKEN_R1"
  revision: "r1"
```

The `revision` identifier describes the credential set in the experiment, not Kubernetes `metadata.resourceVersion`. Seeing the new revision also does not prove the partner accepts the token.

### 3.2. Creating the Observer Deployment

File `observer.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secret-observer
  namespace: secret-update-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: secret-observer
  template:
    metadata:
      labels:
        app: secret-observer
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: observer
          image: busybox:1.36
          command:
            - sh
            - -c
            - exec sleep 86400
          env:
            - name: SECRET_REVISION
              valueFrom:
                secretKeyRef:
                  name: integration-credential
                  key: revision
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: credential
              mountPath: /run/secret-live
              readOnly: true
            - name: credential
              mountPath: /run/revision-fixed
              subPath: revision
              readOnly: true
      volumes:
        - name: credential
          secret:
            secretName: integration-credential
            defaultMode: 288
            items:
              - key: token
                path: token
              - key: revision
                path: revision
```

Within the same container, `SECRET_REVISION`, `/run/secret-live/revision`, and `/run/revision-fixed` all originate from the `revision` key. They exhibit three update behaviors to compare.

`defaultMode: 288` is equivalent to octal `0440`; group 10001 is used to read the volume. The example does not call the Kubernetes API from the container, so no ServiceAccount token is mounted into it.

This utility container merely sleeps for observation; it does not simulate health or business readiness of a Spring application.

### 3.3. Reading Initial State

```shell
kubectl apply -f namespace.yaml
kubectl apply -f credential.yaml
kubectl apply -f observer.yaml
kubectl -n secret-update-lab rollout status deployment/secret-observer --timeout=120s
kubectl -n secret-update-lab get pods -l app=secret-observer
```

Record the Pod name and replace `POD_NAME` in the following commands with that name. Using the same Pod avoids mixing results if the Pod is replaced during practice.

```shell
kubectl -n secret-update-lab exec POD_NAME -c observer -- printenv SECRET_REVISION
kubectl -n secret-update-lab exec POD_NAME -c observer -- cat /run/secret-live/revision
kubectl -n secret-update-lab exec POD_NAME -c observer -- cat /run/revision-fixed
```

All three initial reads are expected to return `r1`. The commands print only the version identifier, never the `token` key.

### 3.4. Updating the Secret and Re-reading the Same Pod

In `credential.yaml`, keep the identifiers unchanged and replace the data section with:

```yaml
stringData:
  token: "DEMO_ONLY_TOKEN_R2"
  revision: "r2"
```

This is a replacement section inside the full manifest, not a standalone manifest. Reapply:

```shell
kubectl apply -f credential.yaml
```

Repeat the three read commands from section 3.3 on the exact same old `POD_NAME`. Once the directory volume receives the update, expected results:

| Read Point in Old Pod | Result |
| --- | --- |
| `printenv SECRET_REVISION` | `r1` |
| `cat /run/secret-live/revision` | `r2` |
| `cat /run/revision-fixed` | `r1` |

If the file in the directory still reads `r1`, read again after a short interval and check Pod events if an operational timeout is exceeded. Do not conclude all three methods retain old values just from reading immediately after `apply`.

### 3.5. Replacing the Pod to Pick Up the New State

```shell
kubectl -n secret-update-lab rollout restart deployment/secret-observer
kubectl -n secret-update-lab rollout status deployment/secret-observer --timeout=120s
kubectl -n secret-update-lab get pods -l app=secret-observer
```

Update `POD_NAME` to the new Pod and read again. In this experiment, once Secret `r2` is available and the rollout finishes, all three read points are expected to show `r2`.

The rollout command does not modify the Secret. It alters the Deployment's template so the controller replaces the Pod; the new Pod sets up environment variables and mounts fresh. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

## 4. In a Spring Application, New Files and New Beans Are Two Different Things

A real-world example uses properties `partner.token` and `partner.revision`. With Spring Boot, you can pick one of two sources:

| Source | Input Configuration for a Real Application |
| --- | --- |
| Environment variables | Set `PARTNER_TOKEN`, `PARTNER_REVISION` using `secretKeyRef` |
| Volume and `configtree` | Mount files `partner.token`, `partner.revision`, then import the directory |

Example configuration for the volume approach:

```yaml
spring:
  config:
    import: "configtree:/etc/partner-secrets/"
```

In the Spring application's volume, map keys to property names:

```yaml
items:
  - key: token
    path: partner.token
  - key: revision
    path: partner.revision
```

The two snippets above are configuration fragments for a real application, not standalone Kubernetes resources. The mount directory must be `/etc/partner-secrets`. The observer Deployment in section 3 used different paths and variable names to easily contrast the three mechanisms.

Spring Boot provides `configtree:` to turn filenames into property names, but this import does not mean every bean is automatically recreated when files change. [Configuration trees in Spring Boot](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.files.configtrees).

### 4.1. Values Captured When Beans Initialize

In a Spring Boot application running Java 17 or higher, an observer bean can be written as follows:

```java
package com.example.rotation;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class RevisionView {

    private final String boundRevision;

    public RevisionView(@Value("${partner.revision}") String revision) {
        this.boundRevision = revision;
    }

    public String boundRevision() {
        return boundRevision;
    }

    public String mountedRevision() throws IOException {
        return Files.readString(
                Path.of("/etc/partner-secrets/partner.revision"),
                StandardCharsets.UTF_8
        );
    }
}
```

This class belongs to a package component-scanned by the Spring Boot application. The `mountedRevision()` method applies only to the volume variant with the path stated above.

After the file on the volume changes from `r1` to `r2`, the singleton in the sample still has `boundRevision = r1`. Calling `mountedRevision()` reopens the file and can see `r2`. There is no contradiction: the two methods read from two different places.

If an HTTP client is created once with a token from a configuration bean, the client may also hold onto the old token. Rebinding configuration, if it occurs, must still proceed to updating the client actively serving requests.

### 4.2. Configuration Sources Can Shadow the Volume

If both `PARTNER_TOKEN` and `configtree:` provide `partner.token`, the environment variable has higher precedence than config data under standard Spring Boot rules. In that case, editing the file does not change the source Spring selects. [Configuration source order](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

When diagnosing, identify both the effective source and the active revision. Do not inspect only the file contents and assume the value inside the bean matches.

## 5. Why Can an Application Reading Files Still Hold Old Data?

### 5.1. Long-Lived Streams or File Descriptors

Secret volumes on Linux use a symlink-based projection mechanism; Kubernetes can publish a new set of files by switching symlink targets. Therefore, keeping a stream open from earlier is not equivalent to reopening the path after an update. [Kubernetes AtomicWriter](https://github.com/kubernetes/kubernetes/blob/master/pkg/volume/util/atomic_writer.go).

In the application:

- Re-read via the logical path when retrieving a new version.
- Close resources after reading; avoid holding open streams indefinitely for a small credential file.
- If using a file watcher, verify the actual event types and how the watcher re-registers when data is replaced.
- Do not modify or depend on internal directory names created by kubelet.

Re-reading on every request can increase I/O and make it hard to control when credentials switch. A controlled reload mechanism usually needs its own cache, revision detection, data validation, and atomic swap of the active credential set.

### 5.2. Reading Multiple Files Is Not an Application Transaction

Suppose a credential consists of username, password, and revision across three files. Even though the projection mechanism publishes a coherent dataset, an application might read username before the switch and password after the switch.

If a pair of values must match strictly, one design option is storing the complete credential in a single structured file, reading it at once, parsing and validating it, and then swapping the configuration object. Another option is checking the revision and re-reading if a change happens mid-read.

This is an application-layer decision; do not assume separate file read calls form a transaction.

### 5.3. Connection Pools and Session Connections

For databases or systems with login sessions, new credentials may only be used when establishing new connections. Already-open connections have their own lifecycle, depending on the server and library.

A rotation plan must verify both new connection creation and existing connections still serving traffic. Avoid treating a single request test on an existing connection as sufficient proof that the entire pool has switched.

## 6. Choosing Rollout or Refresh

### Option A: Controlled Rollout

Suitable when the application uses environment variables, configuration loaded at startup, or clients without an in-process credential-swapping mechanism.

Example strategy snippet of a real application Deployment:

```yaml
spec:
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
```

Sufficient resources are needed for the surge Pod, and readiness must reflect desired serving capability. `maxUnavailable: 0` does not guarantee zero authentication errors if the old credential is revoked before all replicas finish switching.

Modifying Secret data does not automatically alter a Deployment's `.spec.template`, so a native Deployment does not automatically roll out just because a Secret changed. You can trigger a rollout in a pipeline or use a dedicated configured controller.

An annotation containing a public version identifier in `.spec.template.metadata.annotations` can also tie a deployment to a credential revision. It must sit inside the Pod template; changing an annotation only on the Deployment's top-level metadata does not have the same effect.

### Option B: In-Process Reload/Refresh

Suitable when the application has a path to re-read data, validate new configuration, and transition clients to the new state without replacing Pods.

Spring Cloud Kubernetes Configuration Watcher can detect changes and send refresh notifications. With volumes, account for the possibility that an API event arrives before kubelet updates files; refreshing too early can re-read old data. Configure Secret watching, RBAC, notification routes, and a delay suited to the cluster. [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

`@RefreshScope` supports bean lifecycle when a refresh is triggered, but does not itself emit change events and does not replace configuration sources. A bean recreated from old environment variables still receives old values. Client types and `DataSource`s have their own refresh limitations; verify for the version in use. [Spring Cloud Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

Add Watcher or a refresh endpoint only after tracing the full transition chain: new source, new configuration, new client, and requests using the new client.

## 7. Rotation Procedure for Multiple Replicas

Suppose a service has three replicas P1, P2, P3 and the token provider supports a window accepting both old and new tokens. You can organize it as follows:

1. **Issue the new credential set.** Confirm the partner side already accepts the new token before introducing it into the application.
2. **Publish the Secret.** Attach a public revision identifier for observability; do not put tokens in logs or annotations.
3. **Trigger the transition mechanism.** Rollout for environment sources; designed reload/refresh for volume sources.
4. **Verify each replica.** Record the revision used by the application/client and the outcome of an appropriate authentication operation.
5. **Monitor errors and in-flight requests.** Include newly created connections, retries, and background jobs sharing the credential.
6. **Revoke the old credential.** Perform this only once the system's transition criteria have been met.

An observation table might look like:

| Replica | Revision at Source | Revision Client Is Using | Auth Operation |
| --- | --- | --- | --- |
| P1 | `r2` | `r2` | Success |
| P2 | `r2` | `r1` | Still using old token |
| P3 | `r2` | `r2` | Success |

This table shows why “all three volumes have updated” is still not enough to revoke the old token.

This is a suggested workflow when an overlap window exists. If the provider accepts only one credential at a time, design a different cutover and accept or handle the potential brief disruption.

### Readiness, Liveness, and Authentication Evidence

A `Running` Pod only reflects container execution status. Default readiness also does not necessarily test credentials against the target system.

If using an authentication check in readiness, weigh timeout, frequency, and impact during partner outages. Do not use liveness as a rotation controller: continuous restarts can amplify external failures.

DiscoveryClient and Spring Cloud LoadBalancer help find or select instances, but do not prove each instance has switched tokens. Rotation observability still needs per-replica identification or a reliable revision record.

## 8. Immutable Secrets, Versioned Secrets, and Rollback

When `immutable: true` is set, Secret data cannot be updated in-place as in the experiment. When credentials must change, one approach is creating a Secret with a new name and updating references in the Pod template. [Immutable Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#immutable-secrets).

For example, two versions could be named:

```text
integration-credential-r1
integration-credential-r2
```

When switching the application to `r2`, update all relevant template references: `secretKeyRef`, `envFrom`, or `volumes[].secret.secretName`. Modifying the template triggers a rollout and links the deployment revision with the Secret name.

Key distinction during rollback:

| Design | Does a Deployment Rollback Restore the Old Credential? |
| --- | --- |
| One fixed Secret name, data overwritten | Does not automatically restore overwritten Secret data |
| Versioned Secret, old template references old name | Can revert to old reference if old Secret and old credential remain valid |

Do not delete the old Secret or revoke the old token before the agreed rollback window expires. Conversely, if rotation is responding to a compromised credential, do not restore that credential just to make rollback convenient.

## 9. Diagnosing “Secret Changed but Application Has Not Changed”

Follow the order of data source, distribution, application memory, and target system:

| Symptom | Check First | Remediation |
| --- | --- | --- |
| Env still shows old revision | Was the container replaced after the update? | Roll out and verify the new Pod |
| Directory volume still old | Right Secret/namespace/key, delay, and mount events | Wait within an appropriate timeout, then investigate kubelet/mount |
| Only single-file mount stays old | Is `subPath` used? | Replace Pod or mount directory |
| File is new but bean is old | Does bean load at startup and actually support refresh? | Roll out or complete the refresh setup |
| Bean is new but requests fail with old token | What are clients/caches/pools holding? | Transition clients and verify new connections |
| Refresh invoked yet still old | Has the file propagated; which source has precedence? | Fix refresh order/timing or config sources |
| Rollout complete yet some requests still use old | Replicas, jobs, workers, or processes outside Deployment | Inventory all consumers of the credential |

Useful lab commands:

```shell
kubectl -n secret-update-lab get pods -l app=secret-observer -o wide
kubectl -n secret-update-lab describe pod POD_NAME
kubectl -n secret-update-lab get events --sort-by=.lastTimestamp
```

Observe only revision identifiers designed to be non-sensitive. Do not output the entire environment, token contents, heap dumps, or Actuator configuration publicly to prove an update.

After this practice, your conclusion should clearly state the source in use, when the source changed, when the client changed, and how all consumers were verified. With environment variables, the focus is controlled container/Pod replacement; with volumes, you must include the step where the application actually consumes the new data.
