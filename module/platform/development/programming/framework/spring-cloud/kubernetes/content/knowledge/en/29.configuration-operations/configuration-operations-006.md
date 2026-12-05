# Rolling Back to Previous Configuration When a Change Causes Errors

## 1. Context and Objectives

A change to a timeout, retry count, or feature flag can degrade a service even when the application image has not changed. When that happens, configuration recovery must handle both the data source and the state actively used inside each process.

In the **SPRING_CLOUD_KUBERNETES** module, this lesson belongs to the **Configuration Operations** chapter. The goal is to return to a configuration proven to work well when a Spring application receives configuration from a ConfigMap or Secret, via mounted files or the Kubernetes API, potentially using Configuration Watcher for updates.

After this lesson, you will be able to:

- Identify the exact configuration version to restore and its blast radius.
- Distinguish among restoring a ConfigMap, restoring a Deployment, and restoring client state.
- Choose in-place refresh or rollout based on how the application consumes configuration.
- Verify every replica is using the good configuration, rather than relying solely on a command returning success.
- Handle cases where old configuration is no longer compatible or no longer safe.

This lesson uses a non-secret configuration change as an illustration. When Secrets are involved, you must also verify access credential validity and read permissions.

## 2. At Which Layer Does Recovery Succeed?

Configuration state can be divided into four layers:

~~~text
Managed configuration source
    |
    v
ConfigMap/Secret and references in Pod template
    |
    v
File or property source received by the process
    |
    v
Configuration and client actually handling requests
~~~

For example, if the ConfigMap has returned to an 800 ms timeout while the HTTP client still keeps a 50 ms timeout, the incident is not yet resolved.

| Evidence | What does it tell you? | What does it not tell you? |
| --- | --- | --- |
| Config source change recorded | Recovery intent has been saved | Cluster or application has applied it |
| Kubernetes accepts the ConfigMap | API object has been updated | Files inside every Pod have changed |
| Pod template points to good config version | New Pods will use that reference | Every serving Pod has been replaced |
| Environment displays good values | Effective property source changed | SDKs, pools, or beans holding copies have changed |
| Client exhibits proper behavior | One configuration consumption path recovered | All replicas and tasks have converged |
| Errors and latency return to expected levels | Service quality improved | Orchestration system will not reapply the faulty change |

The goal of a rollback is to restore proper serving behavior. Restoring a file is one step in that process.

## 3. Preparing a Reliable Recovery Point

### 3.1. "Previous Version" Must Be Specifically Defined

The version immediately before a change is not necessarily a good version. There may have been multiple quick configuration attempts or an unevaluated canary.

A recovery point should describe:

| Component | Information to retain |
| --- | --- |
| Application | Verified image or digest |
| Configuration | Artifact name, content, and version identifier |
| Environment | Namespace, profiles, and override sources |
| Related Secrets | Version reference and whether still valid |
| Application method | Rollout, refresh, or client self-managed mechanism |
| Evidence | Test results and metrics under comparable load |
| Dependencies | Schemas, external services, or data contracts requiring compatibility |

Do not place Secret contents into incident records or logs merely to prove what the old configuration was. Use managed references and appropriate metadata.

### 3.2. `resourceVersion` Is Not a Configuration History Store

Kubernetes uses `resourceVersion` to represent object versions for read, update, and watch mechanisms. Clients must treat it as an opaque value. [Resource versions in the Kubernetes API](https://kubernetes.io/docs/reference/using-api/api-concepts/).

Do not use `resourceVersion` as a release sequence number, timestamp, or assume you can arbitrarily retrieve old ConfigMap contents from it. Reliable recovery requires preserving approved contents in a configuration management system, versioned artifacts, or controlled backups.

WATCH events, audits, and metadata can assist in building a timeline. They do not replace a complete configuration ready to be restored.

### 3.3. Effective Configuration May Come from Multiple Sources

Spring Boot defines a precedence order among configuration files, environment variables, system properties, command-line arguments, and other sources. [Configuration source precedence](https://docs.spring.io/spring-boot/reference/features/external-config.html).

If an environment variable still overrides timeout to 50 ms, restoring the file to 800 ms is not enough. You must also check profiles, namespace-specific configs, import order, and active references.

A marker such as `ops.config-revision` helps observation, but does not prove every property came from that marker. You must link the marker to configuration sources and actual client behavior.

## 4. Choosing a Recovery Path Based on Loading Method

| How the application receives config | Recovery direction to evaluate |
| --- | --- |
| Versioned ConfigMap/Secret referenced in Pod template | Point template back to good artifact and roll out |
| Environment variables from ConfigMap/Secret | Restore source or reference, then create new Pods |
| Files from standard volume | Restore source, wait for file update, then reapply in application |
| Files mounted via `subPath` | Do not expect automatic updates; usually requires recreating Pods |
| Property source read via API | Restore source and verify reload/refresh mechanism |
| Client or pool lacking safe reload | Prefer a clean replacement boundary, usually a new process |
| Configuration that triggered data mutations | Restore config and handle data consequences separately |

ConfigMaps used as environment variables do not automatically update running processes; volumes have propagation latency and `subPath` does not receive automatic updates. [How Pods consume ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Deciding between refresh and restart must be based on the object consuming the configuration. A singleton bean that copied values into an HTTP client may not change when the property source changes.

For interrelated settings, identify the full set to restore together. Do not revert only the timeout while leaving the faulty version's retry count, backoff, or feature mode behind.

## 5. Scenario: Short Timeout Causes Cascading Errors and Retries

Suppose `orders` calls an inventory read API. In the test environment, `inventory` typically takes 200–300 ms to respond. Verified configuration `runtime-r17` uses an 800 ms timeout and a maximum of two attempts.

Version `runtime-r18` lowers the timeout to 50 ms and raises max attempts to six. Values remain valid data types, yet many requests time out, generating extra retry load.

~~~text
runtime-r17
  timeout: 800 ms
  max-attempts: 2
        |
        | change config, keep image unchanged
        v
runtime-r18
  timeout: 50 ms
  max-attempts: 6
        |
        | confirmed error tied to change
        v
restore runtime-r17 configuration set
~~~

This is an illustrative assumption, not a benchmark or recommended configuration for every service. Retries are appropriate only for operations evaluated for idempotency and time budgets.

In this example, `orders.remote.*` and `ops.config-revision` are contracts defined by the application itself. They are not built-in HTTP client auto-configuration properties of Spring Cloud Kubernetes.

## 6. Approach A: Versioned ConfigMaps and Rollout

### 6.1. Keep the Good Version Under Its Own Name

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime-r17
  namespace: config-ops-lab
  labels:
    app: orders
    config-revision: runtime-r17
immutable: true
data:
  application.yaml: |
    ops:
      config-revision: runtime-r17
    orders:
      remote:
        timeout: 800ms
        max-attempts: 2
        backoff: 100ms
~~~

The faulty version has a different name:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime-r18
  namespace: config-ops-lab
  labels:
    app: orders
    config-revision: runtime-r18
immutable: true
data:
  application.yaml: |
    ops:
      config-revision: runtime-r18
    orders:
      remote:
        timeout: 50ms
        max-attempts: 6
        backoff: 100ms
~~~

Immutable ConfigMaps prevent editing the data of a marked artifact. Each change uses a new name; keep versions still within the recovery window. [Immutable ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Immutability does not mean automatic backups or protection from deletion. Management permissions and artifact cleanup policies must still be appropriate.

### 6.2. Pod Template Currently Pointing to the Faulty Version

Assume the application and Service already exist in the `config-ops-lab` namespace. The Deployment below illustrates the `r18` state; replace the image with an actual application image supporting the properties above:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: config-ops-lab
spec:
  replicas: 3
  minReadySeconds: 10
  revisionHistoryLimit: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
      annotations:
        training.example.com/config-revision: runtime-r18
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: app
          image: registry.example.com/training/orders:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_IMPORT
              value: "file:/etc/orders/application.yaml"
          volumeMounts:
            - name: runtime-config
              mountPath: /etc/orders
              readOnly: true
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
        - name: runtime-config
          configMap:
            name: orders-runtime-r18
~~~

The application needs appropriate Actuator/probe configuration. Readiness reflects ability to receive traffic per design; health `UP` alone does not prove timeout and retry settings are right.

In this example, the image does not change between `r17` and `r18`. Before applying to another system, verify the current image still understands `r17` configuration properly.

### 6.3. Verify the Recovery Point Before Changing References

The commands below are guides for a test environment:

~~~bash
kubectl get configmap orders-runtime-r17 -n config-ops-lab -o 'custom-columns=NAME:.metadata.name,IMMUTABLE:.immutable'
kubectl get deployment orders -n config-ops-lab -o yaml
kubectl get pods -n config-ops-lab -l app=orders -o 'custom-columns=POD:.metadata.name,CONFIG:.spec.volumes[*].configMap.name,READY:.status.containerStatuses[*].ready'
~~~

Compare `r17` contents against the approved artifact, rather than relying solely on the name. Check that the `runtime-config` volume is indeed the ConfigMap to swap and determine whether any deployment actor is still continuously writing `r18`.

### 6.4. Update Only the Configuration Reference and Related Marker

In an example using `kubectl` directly, you can patch by volume name:

~~~bash
kubectl patch deployment orders -n config-ops-lab --type=strategic -p '{"spec":{"template":{"metadata":{"annotations":{"training.example.com/config-revision":"runtime-r17"}},"spec":{"volumes":[{"name":"runtime-config","configMap":{"name":"orders-runtime-r17"}}]}}}}'
kubectl rollout status deployment/orders -n config-ops-lab --timeout=300s
~~~

Strategic merge uses the volume name to merge the array element in this Deployment case. Inspect the template again after patching. If the real structure has different references, prepare the change matching that exact structure; never copy a command blindly while ignoring current state.

Changing the Pod template triggers a rollout: new Pods load the `r17` file at startup, and old `r18` Pods are gradually replaced. The annotation is updated alongside the reference to avoid leaving an `r18` marker on a restored template.

In a declarative or GitOps-managed system, write the change to the right orchestration source per workflow. An emergency patch can be overwritten by the controller if desired state still points to `r18`.

`maxUnavailable` and `maxSurge` pace the update; they do not guarantee service quality across all incidents. Sufficient cluster resources, proper readiness, and application draining behavior are still required.

## 7. When Should You Use `kubectl rollout undo`?

A Deployment creates a revision only when the Pod template changes, and rollback reverts that template portion. It does not store or automatically restore ConfigMap contents modified under the same name. [Deployment rollback scope](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Example without a configuration copy:

~~~text
Deployment Revision 7 -> ConfigMap named orders-runtime
Deployment Revision 8 -> ConfigMap named orders-runtime

orders-runtime content was edited to faulty configuration.

Roll back to revision 7:
    New Pods still read orders-runtime containing the faulty content.
~~~

If using versioned ConfigMaps, an older template can preserve a reference to the good artifact. In that case, a Deployment rollback may fit, though you must still check the image, environment variables, and other fields in the old template.

~~~bash
kubectl rollout history deployment/orders -n config-ops-lab
kubectl rollout history deployment/orders -n config-ops-lab --revision=7
~~~

In an environment verified that Deployment revision 7 contains the exact set to restore, the command can be:

~~~bash
kubectl rollout undo deployment/orders -n config-ops-lab --to-revision=7
kubectl rollout status deployment/orders -n config-ops-lab --timeout=300s
~~~

Number `7` is an illustrative example and must be taken from actual history. It has no automatic relationship to the configuration name `runtime-r17`.

If only configuration needs changing while the old revision would also revert an image or unwanted environment variables, apply a prepared change targeting only the fields needing recovery instead of reverting the whole template.

A paused Deployment cannot be rolled back with this mechanism until resumed. If `pause` was used during incident response, factor that state into the recovery plan; "stop further releases" does not mean reflexively pausing every Deployment. [Paused Deployments and rollback](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

## 8. Approach B: Restoring an In-Place-Modified ConfigMap and Refreshing

### 8.1. Assumptions of This Approach

Suppose the application uses a fixed-name ConfigMap `orders-runtime`, mounts the whole directory, and imports `application.yaml`. Configuration Watcher is deployed to notify when that source changes.

This is a different approach from immutable versioned ConfigMaps. Do not apply it by trying to edit the data of `orders-runtime-r17` marked immutable.

A desired restored version looks like:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
  namespace: config-ops-lab
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "orders"
data:
  application.yaml: |
    ops:
      config-revision: runtime-r17
    orders:
      remote:
        timeout: 800ms
        max-attempts: 2
        backoff: 100ms
~~~

Content must come from the approved version with the complete set of keys and values. When restoring, also check new keys introduced in the faulty version; patching in just a few old values may leave unwanted fields behind.

Never copy an entire old API response and blindly overwrite operational metadata. Restore managed content and metadata while preserving the deployment system's conflict controls.

### 8.2. Complete Recovery Chain to Traverse

~~~text
Restore managed source to approved content
    |
    v
Update orders-runtime
    |
    v
File or API property source receives good data
    |
    v
Watcher or orchestrator triggers application
    |
    v
Appropriate beans/clients are updated
    |
    v
Verify each replica and business flow
~~~

Configuration Watcher supports monitoring ConfigMaps with matching labels, resolving target applications, and sending refreshes. The `apps` annotation helps when the ConfigMap name differs from the application name. [Configuration Watcher and refresh targets](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Watcher is not a history store and does not choose the good configuration version on its own. It only participates in propagating changes to the application per its configured mechanism.

If the source is loaded via API, verify the client receives the new version and the property source is applied. If the source is a volume, inspect the file before concluding the refresh read the right data.

### 8.3. Notifications Can Arrive Before Files

API acceptance of a ConfigMap and kubelet updating the mounted file happen at different times. An overly early refresh notification can cause the application to re-read a file still containing faulty data.

Watcher provides a configurable delay before notifying, such as this snippet in Watcher's own Deployment:

~~~yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0
    value: "config-ops-lab"
  - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
    value: "10000"
~~~

The value `10000` is an example to tune per environment. Never treat a fixed wait duration as proof that every volume has converged. [Watcher refresh delay](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

If the first refresh fails to apply the good version, you need bounded, observable waiting or retries. Avoid firing refreshes continuously without knowing what the property source currently holds.

### 8.4. Refresh Is Not an Atomic Transaction for Every Bean

An accepted refresh call does not prove every client was rebuilt successfully. Lazy beans may only reveal errors on subsequent invocation.

If the application has multiple objects depending on the same configuration set, design consistent application. Never allow requests to see `r17` timeout while the endpoint or retry policy still belongs to `r18`.

You can use a self-managed candidate workflow inside the application:

~~~text
Read configuration snapshot to restore
    -> validate types, constraints, and cross-field relationships
    -> build candidate client
    -> run safe health/smoke check
    -> publish candidate via appropriate synchronization
    -> handle in-flight requests still holding the previous client
~~~

This is a design that must be implemented and tested, not automatic behavior of every refresh annotation. If an object does not support safe runtime replacement, evaluate using a rollout for a fresh process.

Refresh endpoints must be secured and access-restricted. When calling HTTP through a Service, one call may reach only one replica; never use it as a substitute for per-Pod verification.

## 9. Verifying Serving Behavior Has Recovered

### 9.1. Observing Three Layers of Evidence

A verification workflow should cover:

1. **References:** workload or mutable source has returned to the right artifact/content.
2. **Active state:** each process and client has received the good version.
3. **Behavior:** requests traversing the affected path work properly.

Inventory commands for the rollout example:

~~~bash
kubectl get deployment orders -n config-ops-lab -o yaml
kubectl get pods -n config-ops-lab -l app=orders -o 'custom-columns=POD:.metadata.name,CONFIG:.spec.volumes[*].configMap.name,READY:.status.containerStatuses[*].ready'
kubectl get endpointslices -n config-ops-lab -l kubernetes.io/service-name=orders -o yaml
kubectl rollout status deployment/orders -n config-ops-lab --timeout=300s
~~~

For this lesson's non-secret file, you can inspect a specific Pod:

~~~bash
kubectl exec -n config-ops-lab orders-example -c app -- cat /etc/orders/application.yaml
~~~

Replace `orders-example` with an actual Pod name; the command assumes the image has `cat`. Never apply this file-printing technique to configurations containing Secrets or sensitive data.

Having the right file is still not enough. An HTTP client may retain configuration copied at startup, or another source may override values.

### 9.2. Designing Non-Leaking Observability State

The application can provide a custom internal endpoint, for example:

~~~json
{
  "pod": "orders-example",
  "loadedConfig": "runtime-r17",
  "activeClientConfig": "runtime-r17",
  "lastBehaviorCheck": "PASS"
}
~~~

This is not a built-in endpoint of Spring Cloud Kubernetes. `activeClientConfig` must reflect the client actually handling requests, not merely read a marker from Environment and label the entire state.

If using Actuator `env` or `configprops` for diagnostics, expose and authorize strictly as needed. Never turn on full value display as a default rollback step. [Managing and securing Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

### 9.3. Do Not Test Only Once Through a Service

A successful request can repeatedly route to one healthy Pod while another replica still runs faulty configuration.

Check serving Pods and related consumers:

- Primary replicas, canaries, and draining Pods.
- Background workers or Jobs sharing the configuration source.
- Task templates that could spawn new Pods later.
- Instances in other namespaces if they receive the same update notifications.

DiscoveryClient or endpoint lists help identify some instances, but do not replace a complete consumer inventory. Also verify whether Spring Cloud LoadBalancer caches or proxies still hold stale targets.

### 9.4. Using Appropriate Load and Operations

For this lesson's timeout/retry fault, re-measure:

| Signal | What must be proven |
| --- | --- |
| Timeout errors in `orders` | Dropped to expected level after using `r17` |
| `inventory` calls per request | Returned to proper retry policy |
| Request latency | Fits the flow's budget |
| Load and errors on `inventory` | No longer amplified by `r18` |
| Client configuration per replica | No Pod still serving with `r18` |
| Readiness and available replica count | Sufficient serving capacity |
| Long-running or scheduled tasks | No longer generating load with faulty config |

Compare under comparable load conditions and within an observation window sufficient for the affected flow. Do not pick one universal request count or duration for every application.

A verification operation should traverse the exact client and policy that changed. A health endpoint confirming the process is alive cannot replace that test.

## 10. Pitfalls That Easily Cause Rollback Failures

### 10.1. Deleting a Key Does Not Necessarily Restore Running Defaults

If `r18` added a key absent from `r17`, removing the key from the source and refreshing does not guarantee the running object reverts to the intended default state. Spring Cloud notes limitations around removing values during refresh. [Refresh and removed configuration keys](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html).

In this case, state the desired value explicitly, verify rebinding capability, or use a fresh process. Do not invent a "neutral" placeholder value without knowing the exact property semantics.

### 10.2. Some Configurations or Objects Require a Restart

Changing ports, bean lifecycles, certain startup settings, or stateful clients may not suit in-place refresh. `HikariDataSource` is explicitly noted in Spring Cloud documentation as unable to refresh via the standard mechanism. [Refresh Scope limitations](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html).

Do not add `@RefreshScope` to every bean to resolve incidents. Pick the right application boundary, typically a rollout or a supported client-replacement mechanism.

### 10.3. Old Configuration May No Longer Be Compatible

`r17`, which worked well with an old image, may not work with the current image. Property names, data types, profiles, or service contracts may have changed.

If rolling back the image as well, verify compatibility with existing data and dependencies. The key criterion is a "verified compatible component set," not merely "a lower-numbered configuration."

### 10.4. Old Secrets May Already Be Revoked

Reverting to an old Secret reference does not automatically make a token or password valid again at the receiver. Never restore revoked or suspected-compromised credentials merely to make deployment state look like before.

You may need to keep good configuration while referencing a still-valid new credential, then verify that combination. Document clearly that this is a prepared recovery configuration, not a verbatim copy of all old data.

### 10.5. Side Effects Are Not Automatically Undone

If faulty configuration already created transactions, emitted events, or wrote bad data, rollback only stops or alters behavior from the moment it takes effect. It does not automatically reverse side effects that already occurred.

Separate service recovery from data remediation: determine impact scope, compensation mechanisms, and authorization. For retries, never retry side-effecting operations merely because configuration was fixed without assessing idempotency/duplicates.

### 10.6. Distinguishing Orchestration Order from Content Version

Rolling back to restore `r17` content is a new operational decision. If application code only accepts configuration names numerically higher than `r18`, it may reject the very version needing restoration.

You can manage two separate identifiers:

~~~json
{
  "changeId": "rollback-attempt-042",
  "targetConfig": "runtime-r17"
}
~~~

`changeId` represents the new orchestration attempt; `targetConfig` represents the desired content. This is a system metadata design, not a required Kubernetes standard field.

When handling delayed notifications, prevent a stale notification from reintroducing `r18` after `r17` was already decided. The application mechanism must read the current desired state accurately, with idempotency and conflict controls.

## 11. Runbook for Handling a Faulty Configuration Change

### 11.1. Confirm and Contain the Ongoing Change

Record when errors began, the latest change, namespace, workload, and affected flows. Verify correlation via logs, metrics, and behavior; never assume every error appearing near a deployment was caused by configuration.

Prevent the release system from expanding the faulty change further per organizational policy. With GitOps or other controllers, clarify which source holds desired state to avoid two actors continuously overwriting each other.

Preserve the minimum `r18` evidence needed for investigation while protecting sensitive data.

### 11.2. Select the Recovery Point and Application Mechanism

Answer explicitly:

- Which good version is verified, still exists, and remains compatible?
- Is the source to fix a deployment file, ConfigMap, Secret, or template reference?
- Is a refresh or a new process required?
- Are there irreversible changes, such as revoked credentials or changed schemas?
- Which workloads and consumers must be restored?
- Who or which component is responsible for verification?

If no reliable old version exists, prepare a verified hotfix configuration. Never guess "previous default values" mid-incident.

### 11.3. Apply, Monitor, and Verify

Execute the exact prepared change set with controlled conflicts and write permissions. Monitor distribution progress, Pod creation, or refreshes.

A recovery time model can be broken down as:

~~~text
T_recovery = T_detect
           + T_decide
           + T_distribute
           + T_apply
           + T_verify
~~~

Preserving good artifacts, clear metadata, and rehearsed runbooks reduces these phases. Do not measure solely how long `kubectl` takes to return.

If progress stalls, identify the blocked layer: missing artifact, mount failure, API/RBAC, networking, unrefreshable bean, Pod not Ready, or orchestration source overwrite. Avoid mass restarts before knowing whether restarting actually moves processes to the right source.

### 11.4. Finalize Source State and Retention

Once service stabilizes:

1. Sync the managed configuration source with the restored state.
2. Record the faulty version, selected recovery version, application mechanism, and verification results.
3. Retain artifacts and revisions still needed for the rollback window.
4. Clean up old versions per policy after checking all references.
5. Prepare the next fix change through proper testing and scoped rollout.

Do not delete a good ConfigMap as soon as a rollout reports success if Jobs, canaries, or revisions still need it. Conversely, retaining Deployment history does not substitute for retaining the ConfigMaps and images referenced by those revisions.

### 11.5. Permissions and Access Paths

An application that only reads files does not itself need permission to edit ConfigMaps. Configuration Watcher needs permissions and network access matching its watch scope; rollback tooling needs permission to modify only its assigned resources.

API 403 errors, actuator timeouts, or missing patch permissions are issues to resolve at the proper layer. Never grant `cluster-admin` or open all ports to force a rollback through at any cost.

Writing Secrets, calling refresh, and editing Deployments should leave appropriate audit trails. Never log entire configurations as a default audit mechanism.

## 12. Hands-On Practice and Completion Criteria

### 12.1. Primary Scenario

In a test environment with a workload matching the example:

1. Sustain inventory read load using `r17` configuration, recording baseline errors and latency.
2. Deploy `r18` in a controlled scope to observe timeouts and retries.
3. Identify `r17` as the recovery point and verify the artifact still exists.
4. Switch references back to `r17` or use a Deployment revision verified to match.
5. Monitor the rollout and inspect every serving client.
6. Confirm inventory read behavior and metrics have recovered.
7. Verify the orchestration source does not automatically reapply `r18`.

Commands, values, and manifests in this lesson are practice guides. They are not measurements executed on a specific cluster.

### 12.2. Additional Scenarios

| Scenario | What to demonstrate |
| --- | --- |
| Same-named ConfigMap edited, `rollout undo` only | Recognize the old template still reads current faulty content |
| Environment variable overrides restored file | Locate the higher-priority source |
| File is `r17` while client keeps `r18` | Detect at consumption layer and pick proper re-apply mechanism |
| One replica misses refresh notification | Do not conclude from a single successful request via Service |
| Artifact `r17` was pruned | Runbook catches it before causing new Pod mount failures |
| Key from `r18` absent in `r17` | Verify deletion/rebinding or use a fresh process |
| Source controller keeps writing `r18` | Resolve desired state and change ownership |
| Old Secret expired/revoked | Do not use config rollback to restore invalid credentials |

### 12.3. Completion Evidence

The practice meets objectives when:

- A clear and compatible recovery point exists.
- Configuration sources and references are accurate.
- Every required consumer uses the good configuration in live runtime objects.
- Affected flows and service quality have been verified.
- Remaining side effects are identified and handled separately.
- The orchestration system does not reintroduce the faulty change.
- Required history and artifacts are retained per policy.

A reliable rollback workflow connects an approved configuration snapshot to live serving behavior. Every transition step requires evidence at the right layer rather than relying solely on a successful update notification.
