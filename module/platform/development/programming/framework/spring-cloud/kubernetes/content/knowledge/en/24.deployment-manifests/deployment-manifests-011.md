# Verifying Manifests and Applied Resources

## Objectives and scope

In the **Deployment Manifests** chapter of the **SPRING_CLOUD_KUBERNETES** module, post-deployment verification means connecting three pieces of evidence: the intended manifest, the live resources in Kubernetes, and the behavior of the Spring application. A `configured` message only confirms an API operation; it does not prove the application serves the right version, reads the right ConfigMap, or can call other services.

After this lesson, you will be able to:

- Validate manifests against schema and the API server before deployment.
- Compare live resources against the rendered manifest for the target environment.
- Inspect Deployment, ReplicaSet, Pod, probes, Service, and EndpointSlice.
- Verify ServiceAccount, RBAC, ConfigMap, and Secret according to the Spring Cloud Kubernetes features in use.
- Collect evidence for DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher when they belong to the deployment design.

The commands below use **PowerShell** and `kubectl`. This is a practical guide; illustrative outputs are not measurements from a specific cluster.

## 1. Identify what needs to be proven

The work can be split into five layers. Passing one layer does not substitute for evidence at the next layer.

| Verification layer | Question to answer | Typical evidence |
| --- | --- | --- |
| Manifest | Are structure, API versions, and fields valid? | Dry-run, validation messages |
| API server | Do the right resources exist in the right namespace? | `get -f`, UID, spec, diff |
| Controller | Has the controller processed changes and completed the rollout? | Generation, rollout status, replica counts |
| Network and permissions | Does the Service select the right Pods; does the app have needed API permissions? | Selectors, EndpointSlice, RBAC, logs |
| Application | Are version, configuration, and business calls working properly? | HTTP responses, logs, per-replica checks |

For example, two Pods may both be `Running` yet not `Ready`. A Service may exist yet select the wrong labels. A ConfigMap may already contain new data while the Java process still holds old values. Never use a single command as acceptance criteria for an entire deployment.

## 2. Setting up the practice scenario

Suppose the pipeline deployed the `orders-api` application into the `sck-lab` namespace. The final manifest lives in artifact `.\rendered\orders-api.yaml`. If using Helm or Kustomize, take the rendered output for the exact release and environment; do not feed unrendered Helm template expressions into `kubectl apply -f`.

The lesson uses the following conventions; replace them with values from the system under test:

| Component | Convention in example |
| --- | --- |
| Context | `kind-sck-lab` |
| Namespace | `sck-lab`, pre-created |
| Deployment | `orders-api`, 2 desired replicas, no HPA in the example |
| Application container | `orders-api`, listening on port 8080 |
| Pod selection label | `app.kubernetes.io/name=orders-api` |
| Service | `orders-api`, port 80 forwarding to named port `http` |
| ServiceAccount | `orders-api` |
| ConfigMap | `orders-api` |
| Optional Secret | `orders-api-db` |
| Optional dependent service | `inventory-api` |
| Optional Watcher | Deployment `configuration-watcher` |

The image must contain the Spring Boot application and required dependencies. Configuration loading, discovery, profiles, and management endpoints must be set according to the Spring Boot/Spring Cloud release locked by the project. Declaring a ConfigMap or environment variable does not automatically add a starter into the image.

The YAML snippets below show **relationships to verify**, not a complete manifest bundle to copy for deployment:

```yaml
# Relevant portion of Deployment orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
    spec:
      serviceAccountName: orders-api
      containers:
        - name: orders-api
          # image is taken from the actual release artifact
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
---
# Relevant portion of Service orders-api
spec:
  selector:
    app.kubernetes.io/name: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

If Actuator uses a separate management port, match probes to that port. The named port `http` in the example points to application port 8080, not automatically to any management port.

Set variables for the verification session:

```powershell
$clusterContext = 'kind-sck-lab'
$namespace = 'sck-lab'
$manifestPath = '.\rendered\orders-api.yaml'
$deploymentName = 'orders-api'
$serviceName = 'orders-api'
$selector = 'app.kubernetes.io/name=orders-api'
```

Run the command blocks in the same PowerShell session. All paths, contexts, and resource names must be replaced before running.

## 3. Confirming the cluster and namespace

Start by confirming the target:

```powershell
kubectl config current-context
kubectl config get-contexts $clusterContext
kubectl --context $clusterContext cluster-info
kubectl --context $clusterContext get namespace $namespace
kubectl --context $clusterContext -n $namespace get deployment $deploymentName
```

In subsequent steps, `--context` and `-n` are always passed explicitly. You do not need to alter the operator's default context or namespace.

Read each error at the right layer:

- Cannot reach the API server: troubleshoot connectivity or kubeconfig first.
- `Unauthorized`: verify credentials of the user running the command.
- `Forbidden`: the current identity lacks permission for that operation.
- `NotFound`: verify context, namespace, name, and whether the resource has been created yet.

`-n` does not override a different `metadata.namespace` declared inside the manifest. Check namespaces inside the rendered output; resources such as Namespace or ClusterRole are non-namespaced by nature.

## 4. Validating manifests before applying

### 4.1. Client-side dry-run

```powershell
kubectl --context $clusterContext -n $namespace apply `
  --dry-run=client --validate=strict -f $manifestPath
if ($LASTEXITCODE -ne 0) {
    throw 'Manifest has not passed client-side validation.'
}
```

This step catches syntax errors, wrong data types, and many schema errors before write operations. It creates no resources. However, `kubectl` may still contact the cluster for API/schema metadata; `client` does not mean it always works offline.

### 4.2. Server-side dry-run matching the deployment method

Suppose the pipeline uses server-side apply with field manager `sck-release`:

```powershell
kubectl --context $clusterContext -n $namespace apply `
  --server-side --field-manager=sck-release `
  --dry-run=server --validate=strict -f $manifestPath
if ($LASTEXITCODE -ne 0) {
    throw 'API server did not accept the manifest during dry-run.'
}
```

Server dry-run sends the request through API server processing without persisting resources. `--validate=strict` requests strict validation; server-side validation capability also depends on the cluster. See [kubectl apply documentation](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/) and [Kubernetes API Dry-run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run).

The apply mode and field manager must match the real pipeline. Do not switch field management methods solely to pass a check.

| Message or symptom | What to check |
| --- | --- |
| `no matches for kind` | API version, supported resources, whether CRD is installed |
| Unrecognized field | Misspelled field name, wrong indentation level, or wrong schema |
| `field is immutable` | Modifying a field that cannot be updated in place |
| Admission rejected | Policies, quotas, security requirements, or webhooks |
| Field manager conflict | Who owns that field; is another controller managing it? |
| Missing Namespace or CRD | Prepare dependencies in order first |

Server dry-run does not pull images, schedule Pods, start Spring, or test whether a password connects to a database. Nor is it a temporary transaction creating every dependency: a Namespace or CRD dry-run at the top of a file does not actually appear for resources later in the file.

Do not reach for `--validate=false` or `--force-conflicts` as a knee-jerk reaction to errors.

## 5. Comparing intended manifests with current state

### 5.1. Reading diff

```powershell
kubectl --context $clusterContext -n $namespace diff `
  --server-side --field-manager=sck-release -f $manifestPath
$diffExitCode = $LASTEXITCODE

switch ($diffExitCode) {
    0 { 'No differences according to kubectl diff.' }
    1 { 'Differences found: inspect every change before proceeding.' }
    default { throw "Failed to generate diff. Exit code: $diffExitCode" }
}
```

Per [kubectl diff documentation](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_diff/), code `0` means no differences, `1` means differences exist, and greater than `1` indicates an error. CI/PowerShell handling of native commands must accept this convention; do not equate every non-zero exit code with a tool error. The command also relies on a `diff` program being present or properly configured on the machine.

Before applying, image or config differences may be intended changes. After applying, any remaining differences must be explainable. HPA managing replicas or admission webhooks injecting sidecars are factors to reconcile against the design.

Diff can display Secret data if inputs contain Secrets. View output only in authorized environments; never dump raw diffs containing secrets into CI logs or reports.

### 5.2. Distinguishing apply from post-apply verification

If practicing deployment in the lab and you have approved the differences, the operation that actually modifies the cluster is:

```powershell
kubectl --context $clusterContext -n $namespace apply `
  --server-side --field-manager=sck-release -f $manifestPath
if ($LASTEXITCODE -ne 0) {
    throw 'Apply failed or only partially applied resources.'
}
```

If the pipeline already applied, begin verification from current state; do not re-run write commands merely to inspect resources.

A multi-object file is not applied atomically as all-or-nothing. If the Service updated while the Deployment errored, the cluster may be partially updated. Read the outcome of each object.

## 6. Inventorying created resources

```powershell
kubectl --context $clusterContext -n $namespace get -f $manifestPath

kubectl --context $clusterContext -n $namespace get `
  deployments,replicasets,pods,services,configmaps,serviceaccounts,roles,rolebindings `
  -l $selector

kubectl --context $clusterContext -n $namespace get deployment $deploymentName -o yaml
kubectl --context $clusterContext -n $namespace get service $serviceName -o yaml
```

`get -f` looks up objects identified in the manifest. Label-based queries only find resources that actually carry that label; if a RoleBinding has no label attached, it will not appear in this query.

`kubectl get all` also does not list every resource type. Query ConfigMaps, Secrets, RBAC, Ingress, or NetworkPolicy directly when they belong to the release scope.

When reading live YAML, pay attention to:

- `metadata.namespace` and `metadata.name`: confirm the exact target.
- `metadata.uid`: distinguish the current object from an older same-named object that was deleted and recreated.
- `spec`: check image, selector, ServiceAccount, ports, and config references.
- `status`: state reported by controllers.
- `ownerReferences`: trace Pods to ReplicaSet and ReplicaSet to Deployment.

Objects from the API may include defaults, `resourceVersion`, `status`, or controller-added fields. Plain-text comparison of entire YAML documents creates lots of noise. Compare relevant fields and use `diff` in the matching apply mode.

Do not treat `resourceVersion` as a business version number or a guarantee of when the application loaded configuration.

## 7. Verifying the Deployment completed rollout

### 7.1. Waiting for rollout with an explicit timeout

```powershell
kubectl --context $clusterContext -n $namespace rollout status `
  "deployment/$deploymentName" --timeout=180s
if ($LASTEXITCODE -ne 0) {
    throw 'Rollout incomplete; inspect Deployment, Pods, and Events.'
}

kubectl --context $clusterContext -n $namespace get deployment $deploymentName
kubectl --context $clusterContext -n $namespace describe deployment $deploymentName
kubectl --context $clusterContext -n $namespace get replicasets -l $selector
```

`--timeout=180s` is how long the CLI waits, not a change to the Deployment's `progressDeadlineSeconds`. Choose the timeout based on the application's startup time and rollout characteristics.

A complete rollout requires new replicas to be ready to serve and old replicas replaced. `Available=True` alone can still hold true while old replicas are serving. Check update status rather than relying on a single condition. See [Deployment Status](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#deployment-status).

### 7.2. Reading generation and replica counts

```powershell
$deploymentJson = kubectl --context $clusterContext -n $namespace get `
  deployment $deploymentName -o json
if ($LASTEXITCODE -ne 0) {
    throw 'Could not read Deployment.'
}
$deployment = ($deploymentJson -join [Environment]::NewLine) | ConvertFrom-Json

[pscustomobject]@{
    Generation         = $deployment.metadata.generation
    ObservedGeneration = $deployment.status.observedGeneration
    Desired            = $deployment.spec.replicas
    Updated            = $deployment.status.updatedReplicas
    Ready              = $deployment.status.readyReplicas
    Available          = $deployment.status.availableReplicas
    Total              = $deployment.status.replicas
}
$deployment.status.conditions | Format-Table type, status, reason
```

In the 2-replica example, the expected steady state has the controller observing the current generation, Updated/Ready/Available/Total all equal to 2, and rollout status succeeding. Count fields may be absent before any corresponding replicas exist; do not interpret an empty field as “achieved”.

This example is for an application without HPA. When an autoscaler is active, desired replicas must be checked against the controller managing it. If another release occurs during inspection, re-verify the revision and image of the release being evaluated.

### 7.3. Confirming the image on actual Pods

```powershell
kubectl --context $clusterContext -n $namespace get pods -l $selector -o wide

kubectl --context $clusterContext -n $namespace get pods -l $selector `
  -o 'jsonpath={range .items[*]}{.metadata.name}{"\n"}{range .status.containerStatuses[*]}{.name}{" image="}{.image}{" imageID="}{.imageID}{"\n"}{end}{end}'
```

Compare the image in the Deployment against live containers and the `imageID` reported by the runtime. With mutable tags, checking the tag alone does not prove identical contents. For multi-architecture images, the manifest-list digest and platform-specific digest may differ; cross-check via artifact/registry per project procedure.

Inspect application containers and sidecars separately. A healthy sidecar does not prove the Spring process is working.

## 8. Reading Pod status, probes, and Events

Pick an actual Pod name from the output above:

```powershell
$podName = '<actual-pod-name>'

kubectl --context $clusterContext -n $namespace describe pod $podName
kubectl --context $clusterContext -n $namespace logs $podName `
  -c orders-api --tail=150
kubectl --context $clusterContext -n $namespace get events `
  --field-selector "involvedObject.name=$podName" `
  --sort-by=.metadata.creationTimestamp
```

If the container restarted and logs from the previous run remain:

```powershell
kubectl --context $clusterContext -n $namespace logs $podName `
  -c orders-api --previous --tail=150
```

`--previous` is only useful when a prior run is retained. Having no previous logs does not prove the container never experienced issues.

| Symptom | What to check next |
| --- | --- |
| `Pending` | Scheduling, requests/limits, quotas, node affinity, volumes |
| `ImagePullBackOff` | Image name, tag/digest, registry, and `imagePullSecret` |
| `CreateContainerConfigError` | Whether referenced ConfigMap/Secret/key exists |
| `CrashLoopBackOff` | Previous logs, Spring startup errors, exit code, memory |
| `Running` yet not `Ready` | Probes, ports, paths, startup duration, readiness gates |
| Restart count rising | Liveness, `OOMKilled`, or process crash; check Last State |

Events have finite retention. Seeing no error Events is not enough to conclude no errors occurred.

Spring Boot provides readiness/liveness health groups for Kubernetes. Verify exact paths, ports, and access policies. If the management port is separate, management endpoints may keep answering while the business port fails; add business checks as well. For slow-starting apps, evaluate `startupProbe` to avoid premature restarts. Do not tie failures of arbitrary external systems into liveness. See [Kubernetes Probes in Spring Boot](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

## 9. Checking Service, EndpointSlice, and HTTP path

### 9.1. Cross-checking selector and ports

```powershell
kubectl --context $clusterContext -n $namespace describe service $serviceName
kubectl --context $clusterContext -n $namespace get pods -l $selector --show-labels

kubectl --context $clusterContext -n $namespace get endpointslices.discovery.k8s.io `
  -l "kubernetes.io/service-name=$serviceName" -o yaml
```

For the Service with selector in this lesson, trace the chain:

```text
Service orders-api:80
  -> selector app.kubernetes.io/name=orders-api
  -> Selected Pod
  -> targetPort http
  -> containerPort 8080
  -> process actually listening on port 8080
```

Inspect addresses, ports, `targetRef`, and endpoint conditions. Having Pods with matching labels is not enough if endpoints are not ready. Also account for designs like `publishNotReadyAddresses` or selectorless Services when used. See [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/).

If the project's Spring client still reads the `Endpoints` API, also check:

```powershell
kubectl --context $clusterContext -n $namespace get endpoints $serviceName -o yaml
```

Inspecting EndpointSlices checks Kubernetes resources; it does not switch DiscoveryClient to the EndpointSlice API.

### 9.2. Separating single-Pod testing from Service testing

To check a specific Pod, run in the first terminal:

```powershell
kubectl --context $clusterContext -n $namespace port-forward `
  "pod/$podName" 18080:8080
```

In another terminal:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/actuator/health/readiness'
```

Then call a real business API over the same connection and compare against expected output. Business API paths belong to your application; Spring Boot does not provide a built-in endpoint to test releases or DiscoveryClient.

Port-forwarding to a Pod tests the process on that Pod, not DNS or routing through ClusterIP. Even port-forwarding to a Service does not fully verify in-cluster Service networking.

To test the Service, use an authorized diagnostic Pod that has `curl` and sits in a network position comparable to real callers:

```powershell
$diagnosticPod = '<diagnostic-pod-with-curl>'
$serviceUrl = 'http://orders-api.' + $namespace +
    '.svc.cluster.local:80/actuator/health/readiness'

kubectl --context $clusterContext -n $namespace exec $diagnosticPod -- `
  curl --fail --show-error --silent --connect-timeout 3 --max-time 10 $serviceUrl
```

The example uses cluster domain `cluster.local`; replace it if your cluster uses another domain. A successful response proves one call reached a backend, not that every replica serves the right configuration. Distinguish HTTP 401/403 from DNS failures, timeouts, or connection refused.

If NetworkPolicies depend on caller labels/namespace, a diagnostic Pod with different permissions may yield different results than the real application. Compare against the real caller path before concluding.

## 10. Verifying ConfigMap and Secret based on how the app consumes them

### 10.1. Checking objects and references

```powershell
kubectl --context $clusterContext -n $namespace get configmap orders-api -o yaml
kubectl --context $clusterContext -n $namespace describe secret orders-api-db
kubectl --context $clusterContext -n $namespace get deployment $deploymentName -o yaml
```

Query Secrets only when that component is actually used. `describe secret` shows metadata and key names/sizes without printing raw values like `get secret -o yaml`. Key names and metadata must still be handled according to system policies.

Verify names, namespaces, keys, volume mounts, `envFrom`, or `valueFrom`. A Secret existing does not prove the username/password is valid for the target service. A missing required key and a business authentication failure are two distinct issues.

For Spring Cloud Kubernetes reading ConfigMaps via the API, verify `spring.application.name`, config source names, namespace, and source/profile lists. A ConfigMap named per default convention does not mean every override is right. See [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

### 10.2. Distinguishing Kubernetes updates from Spring updates

| How configuration is consumed | When the Kubernetes object changes | Additional evidence needed |
| --- | --- | --- |
| Env vars from ConfigMap/Secret | Running process keeps old values | New Pod starts with new configuration |
| Regular projected volume | Content can update after sync delay | File changed and application reloaded it |
| Mount via `subPath` | Does not automatically receive source updates | Pod recreation workflow or designed replacement mechanism |
| Spring Cloud Kubernetes reading API | Depends on read settings and refresh | Right source, right permissions, beans use new values |
| Configuration Watcher | Can emit notifications per design | Right instances receive signal, post-refresh behavior is right |

Sync mechanics are described in [Mounted ConfigMaps are updated automatically](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically) and [Using Secrets as files from a Pod](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod).

To observe non-sensitive configuration, the lab can dedicate a key such as `demo.config-version`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api
  namespace: sck-lab
data:
  application.yaml: |-
    demo:
      config-version: "cfg-2026-11-24-01"
```

This is a key defined by convention in the sample application, not a built-in Spring property. The application must provide a safe way to observe it, such as logging the non-secret config version or returning it via a designed internal endpoint. Never expose the entire Environment or Secret values for verification.

Modifying a ConfigMap alone does not automatically trigger a rollout. Identify the mechanism your project uses: creating new Pods via the release workflow, checksums in the Pod template, or supported refresh. With refresh, prove that request-handling beans received the new values; a successful response from the refresh endpoint alone is not enough.

If two replicas exist, verify configuration on both. Repeatedly calling through the Service does not guarantee you hit every Pod.

## 11. Checking ServiceAccount and RBAC using the application's identity

Operator accounts and Pod accounts can hold different permissions. Your ability to read a ConfigMap with `kubectl` does not prove the application can read it.

Inspect `serviceAccountName` on live Pods and its bindings:

```powershell
kubectl --context $clusterContext -n $namespace get pod $podName `
  -o 'jsonpath={.spec.serviceAccountName}{"\n"}'

kubectl --context $clusterContext -n $namespace get serviceaccount orders-api
kubectl --context $clusterContext -n $namespace get role <role-name> -o yaml
kubectl --context $clusterContext -n $namespace get rolebinding <rolebinding-name> -o yaml
```

Replace `<role-name>` and `<rolebinding-name>` with names from your manifests. Verify `roleRef`, ServiceAccount name, and namespace in `subjects`; do not merely check that a RoleBinding exists.

Then test required permissions:

```powershell
$serviceAccountIdentity = 'system:serviceaccount:' + $namespace + ':orders-api'

kubectl --context $clusterContext -n $namespace auth can-i `
  get configmaps/orders-api --as $serviceAccountIdentity

kubectl --context $clusterContext -n $namespace auth can-i `
  list services --as $serviceAccountIdentity

kubectl --context $clusterContext -n $namespace auth can-i `
  watch endpointslices.discovery.k8s.io --as $serviceAccountIdentity
```

`--as` requires the tester to have impersonation permissions. If impersonation is denied, that is not proof that the ServiceAccount lacks ConfigMap read permission. See [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Pick checks matching the actual implementation and enabled features:

| Feature | Resources/permissions to verify per release |
| --- | --- |
| Reading ConfigMaps via API | ConfigMap, namespace scope; `get/list` depending on read mode |
| Direct discovery via Kubernetes API | Service, Endpoints or EndpointSlice; Pod if implementation/features require |
| Watching changes | Add `watch` and list initialization permissions needed |
| Reading Secrets via API | Only Secret permissions genuinely used |
| Dedicated Watcher | Watcher's own ServiceAccount and RBAC |
| Env vars/volumes only | Do not assume Pods need ConfigMap/Secret API read permissions |

For EndpointSlice, the rule's API group is `discovery.k8s.io`, not the empty core group. Example rule when the client actually uses EndpointSlice:

```yaml
rules:
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

This is an illustrative rule, not a complete Role for every application. Check [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html) and your release before finalizing APIs/permissions.

For multi-namespace discovery, check permissions in each target namespace. Do not escalate to `cluster-admin` as a quick fix for `Forbidden` errors. Beyond RBAC, API access can also fail due to tokens, CA, namespace resolution, or network connectivity.

## 12. Verifying selected Spring Cloud Kubernetes features

### 12.1. DiscoveryClient and Spring Cloud LoadBalancer

When the application calls `inventory-api` via DiscoveryClient, check **inventory-api**'s Service and endpoints, search namespaces, filters, and selected ports. If Kubernetes has endpoints while the client returns an empty list, check discovery configuration and API logs instead of simply restarting the caller.

With Spring Cloud LoadBalancer, identify whether `POD` or `SERVICE` mode is active and trace the actual addresses selected. Both modes select targets differently; see [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

Execute a business call from `orders-api` to the dependent service and record results/traces per system observability. Successfully calling DNS with `curl` does not prove the Spring client path works. If the application only needs Service DNS and does not use DiscoveryClient, mark the discovery step as not applicable.

### 12.2. Configuration Watcher when included in the design

Check Watcher along the chain: controller rollout, watched namespaces, ServiceAccount/RBAC, resource filters, target applications, and refresh delivery. With matching filter configuration, ConfigMaps may use the label `spring.cloud.kubernetes.config: "true"`. HTTP refresh typically posts to `/actuator/refresh`; verify ports, paths, and access permissions. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

```powershell
kubectl --context $clusterContext -n $namespace rollout status `
  deployment/configuration-watcher --timeout=180s

kubectl --context $clusterContext -n $namespace logs `
  deployment/configuration-watcher --tail=150
```

In the lab, change a non-sensitive value through the configuration workflow and check it on each instance. Compare the change timestamp, Watcher notification, and value used by business requests. If refresh arrives before projected files sync, assess the lag and reload behavior.

If the design uses rollouts for config updates, Watcher may be unnecessary. Only deploy and grant permissions for features genuinely required.

## 13. Walking through an end-to-end failure scenario

Suppose the pipeline reports apply succeeded, the Deployment has 2 replicas, and the ConfigMap already contains `cfg-2026-11-24-02`, yet some requests still use the old configuration.

Follow the evidence:

1. Confirm the context/namespace and image of the release under inspection.
2. Inspect each Pod, ReplicaSet, and creation timestamps to see if old Pods or another rollout exist.
3. Determine whether configuration is supplied via environment variables, files, or API.
4. If via environment variables, inspect the workflow for creating new Pods; refresh does not change environment variables of already-running processes.
5. If via files, inspect projected contents, `subPath`, and whether the application re-reads files.
6. If via API/Watcher, inspect sources, permissions, instances receiving events, and bean refreshability.
7. Check every Pod via its non-secret config version.
8. Re-test business calls over the caller's real network path.

A useful conclusion names the failure layer and evidence. For example: “Pods A and B share the same image; the ConfigMap changed; both read values via environment variables and no new Pods were created, so processes still use startup configuration.”

That conclusion leads to the right fix in the release workflow. “Kubernetes has not updated yet” is too vague to decide how to fix it.

## 14. Recording evidence and acceptance criteria

Verification reports must bind to context, namespace, release/image, and measurement timestamp. This is a **blank template**, not confirmation that a deployment passed:

```text
Context: <verified-context>
Namespace: <namespace>
Release/Image: <release-and-digest>
Timestamp: <timestamp-with-timezone>

Manifest validation: NOT_RUN
API inventory/diff: NOT_RUN
Deployment rollout: NOT_RUN
Pod/probes/restarts: NOT_RUN
Service/EndpointSlice: NOT_RUN
ConfigMap/Secret references: NOT_RUN
Feature-based RBAC: NOT_RUN
Business HTTP: NOT_RUN
Discovery/LoadBalancer: NOT_RUN or NOT_APPLICABLE + reason
Configuration Watcher: NOT_RUN or NOT_APPLICABLE + reason

Evidence: <commands/outputs-filtered-of-sensitive-data>
Remaining discrepancies: <description>
Conclusion: <PASS/FAIL/INCONCLUSIVE>
```

Use `PASS` only when evidence exists for the corresponding criterion. `NOT_APPLICABLE` must state an architectural reason; never use it to hide a skipped step. `INCONCLUSIVE` fits when observation permissions are missing or another release is concurrently mutating state.

Before accepting a deployment, cross-check:

- Right cluster, namespace, rendered artifact, and release.
- Validation succeeded; remaining diffs are explained.
- All resources within release scope exist; names/keys match.
- Rollout completed, Pods run the right image, and probes pass.
- Service selects the right backends; business HTTP path works.
- Non-sensitive configuration is observable on every instance requiring verification.
- API permissions match features; no unresolved authorization errors remain.
- DiscoveryClient, LoadBalancer, or Watcher verified when required by design.

## 15. Practice exercises

Perform the following scenarios in a lab where changes and rollbacks per project procedures are permitted after recording results:

1. Make the Service selector mismatch Pod labels. Compare Deployment rollout, EndpointSlice, and calls via the Service. Explain why the rollout can still succeed.
2. Break one ConfigMap key referenced as required by a container. Predict the difference between a passing dry-run and the failure when kubelet prepares the container, then inspect Events.
3. Update `demo.config-version` when configuration is supplied via environment variables. Compare the ConfigMap in the API with the application's value before and after the release workflow creates new Pods.
4. For an application using direct discovery, run the appropriate permission checks to determine the actual APIs it needs to read. Explain why operator permissions do not substitute for ServiceAccount permissions.

For each scenario, record: symptoms, inspection commands, failure layer, root cause, and recovery evidence. The goal is to prove deployment state from manifests through to Spring behavior, rather than merely collecting success messages from individual commands.
