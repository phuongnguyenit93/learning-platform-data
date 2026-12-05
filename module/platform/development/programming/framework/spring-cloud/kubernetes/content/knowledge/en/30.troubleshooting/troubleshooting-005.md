# Service Has No Endpoints Due to Selector or Readiness

In the **Troubleshooting** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson covers situations where a Service exists but has no ready backends to receive requests. Two common causes are a Service selector failing to select the right Pods and selected Pods not passing readiness.

You need to determine where "no endpoints" is observed: no addresses in EndpointSlice, addresses present but not ready, or the application's `DiscoveryClient` returning no instances. These situations require different fixes; increasing retries or changing LoadBalancer configuration before distinguishing them can delay finding the root cause.

## 1. Scenario and Troubleshooting Goal

Suppose `checkout` calls the `inventory` service in the `shop` namespace. Kubernetes already has an `inventory` Service and three Pods from a Deployment of the same name. Requests from `checkout` fail; logs at one call layer state no instances were found or the backend could not be reached.

There are two configuration bugs in this hands-on scenario:

- The Service selects label `app=inventory`, while the Pods only carry `app.kubernetes.io/name=inventory`.
- The readiness probe calls `/actuator/health/ready`, whereas the application serves `/actuator/health/readiness`.

After fixing the selector, the system still cannot recover because the second readiness error remains. This is why you must complete the entire verification chain instead of stopping as soon as you find one discrepancy.

After this lesson, you can:

1. Distinguish the Service, selected Pods, EndpointSlice addresses, and instances received by Spring.
2. Cross-check the selector against Pod labels in the right namespace.
3. Read readiness, probe failures, container status, and readiness gates.
4. Fix the authoritative configuration source and verify requests succeed over the real call path.

The manifests and commands are examples for a lab or an environment with appropriate permissions. This lesson does not assume every Service failure returns the same HTTP status: ingress, gateways, clients, and network mechanisms can surface them differently.

## 2. Understand the Backend Selection Chain and Observation Points

For a regular Service with a selector:

```mermaid
flowchart LR
    A[Service and selector] --> B[Pods in same namespace matching labels]
    B --> C[Pod address and status]
    C --> D[EndpointSlice and endpoint conditions]
    D --> E[Service network path or discovery source]
    E --> F[Client selects backend and sends request]
```

The EndpointSlice controller watches Pods matching the selector and updates the corresponding EndpointSlices. A Service name does not automatically select a same-named Deployment; Pod selection lives in the selector. [Kubernetes: Service](https://kubernetes.io/docs/concepts/services-networking/service/).

| Observation | What can you conclude? | What cannot be concluded yet? |
| --- | --- | --- |
| Service has a ClusterIP | Service object and address were allocated | Matching Pods or ready backends exist |
| DNS resolves the Service | Name resolution path returns a result | Connections to a backend will succeed |
| Pod is in `Running` phase | Pod entered the running lifecycle phase | All containers and readiness conditions pass |
| EndpointSlice has addresses | Endpoints are represented in the slice | Endpoints are eligible to receive traffic |
| `DiscoveryClient.getInstances()` is empty | Client has no instances in its returned set | Kubernetes definitely has no backend addresses |
| Pod Ready and endpoint ready | Eligible backend exists at the observed status layer | App port, network policy, and business requests are definitely right |

Service DNS often still resolves even when backends are unready; headless Services publish addresses differently and must be evaluated separately. [Kubernetes: DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

### Three States to Name Precisely

1. **No Pods selected:** selector mismatch, wrong namespace, or workload has not created Pods yet.
2. **Pods/addresses exist, but no ready backends:** probes, containers, readiness gates, or termination lifecycle are blocking traffic eligibility.
3. **Kubernetes has ready backends, but the client cannot use them:** discovery namespace, filters, RBAC, cache, API selection, ports, or network path must be checked next.

Do not treat a single "no instances" log as sole proof to pick the first branch.

## 3. Collect Initial Evidence with Read-Only Commands

### 3.1. Confirm the Right Service and Namespace

```powershell
kubectl get service inventory -n shop -o yaml
kubectl get pods -n shop --show-labels
kubectl get deployments,replicasets -n shop
kubectl get endpointslices -n shop -l kubernetes.io/service-name=inventory
```

Record the timestamp and deployment revision when a rollout is active. Outputs taken at different times may describe different Pods.

If query permissions are denied, that is an observation boundary, not proof the resource does not exist. Do not grant admin rights to the runtime just to run a diagnostic pass.

Kubernetes documentation recommends inspecting the Service definition, Pods matched by the selector, and EndpointSlices when debugging Services. [Kubernetes: Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/).

### 3.2. Use the Live Selector Itself to Find Pods

PowerShell script to avoid retyping a selector that differs from the actual live configuration:

```powershell
$targetNamespace = 'shop'
$targetService = 'inventory'
$serviceSnapshot = kubectl get service $targetService -n $targetNamespace -o json
if ($LASTEXITCODE -ne 0) {
    throw 'Unable to read Service; cannot draw conclusions about selector yet.'
}
$serviceObject = $serviceSnapshot | ConvertFrom-Json
if ($null -eq $serviceObject.spec.selector) {
    throw 'Service has no selector; determine the Service type and the controller managing backends.'
}
$selectorParts = @(
    foreach ($entry in $serviceObject.spec.selector.PSObject.Properties) {
        '{0}={1}' -f $entry.Name, $entry.Value
    }
)
if ($selectorParts.Count -eq 0) {
    throw 'No selector available to run the Pod selection check.'
}
$selectorText = $selectorParts -join ','
Write-Output ('Service selector: {0}' -f $selectorText)
kubectl get pods -n $targetNamespace -l $selectorText -o wide --show-labels
```

A Service selector matches Pods in the Service's own namespace; a Pod with the same labels in another namespace does not become a backend via this selector mechanism. All key/value pairs in the selector must be satisfied together.

If the Service has no selector or is `ExternalName`, do not add a selector just to turn it into the standard pattern. Determine whether it is designed for external backends, EndpointSlices managed by another component, or a DNS alias.

### 3.3. Branch from the Query Result

| Selector query result | Next step |
| --- | --- |
| No Pods | Check labels, namespace, desired replicas, and Pod creation status |
| Pods exist but have no PodIP | Check scheduling, network/container initialization, and Pod events |
| Pods have PodIP but Ready=False | Enter the readiness and container lifecycle branch |
| Pods have PodIP, Ready=True, but slice does not reflect them | Check port mapping, Service/controller, owner/managed-by, and sync lag |
| Slice has ready backends, but client returns empty/error | Enter the Spring discovery or post-discovery networking branch |

## 4. Selector Branch: Fix the Pod-Selection Relationship, Not Names to Look Alike

### 4.1. Compare the Exact Metadata Fields

Pod template of the Deployment in this scenario:

```yaml
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: inventory
  template:
    metadata:
      labels:
        app.kubernetes.io/name: inventory
```

Misconfigured Service:

```yaml
spec:
  selector:
    app: inventory
```

The two keys `app` and `app.kubernetes.io/name` are different. Kubernetes does not infer that they mean the same thing. Labels on `Deployment.metadata.labels` or `Service.metadata.labels` also do not substitute for labels on the Pod itself.

Desired Service diff:

```diff
 spec:
   selector:
-    app: inventory
+    app.kubernetes.io/name: inventory
```

Remove the old key when it is no longer part of the contract, rather than only adding the new key. If both keys remain in the selector, Pods must match both and the backend set can stay empty.

### 4.2. Selector Mismatches That Are Easily Missed

| Mismatch | Example |
| --- | --- |
| Wrong key | `app` differs from `app.kubernetes.io/name` |
| Wrong value | `inventory-api` differs from `inventory` |
| Overly narrow selector | Retains `version=v1` while new Pods carry `version=v2` |
| Wrong placement | Label is only on Deployment metadata, not on the Pod template |
| Wrong namespace | Service in `shop`, Pods in `inventory-system` |
| Wrong chart instance | Service selects an older release instance |
| Workload has no Pods | Replicas set to 0, scheduling failure, or rollout hasn't created containers |

Do not remove all selectors to "match more broadly". Selecting the wrong Pods can route traffic to another application or version. For an existing Deployment, also do not edit the Deployment's managing selector just to match a Service; that is a separate contract with update constraints.

### 4.3. Verify After Fixing the Selector

Fix the manifest/chart/GitOps source managing the Service, then re-read the live Service and re-run the exact selector. Confirm the selected Pod set matches the expected application name, version, and namespace.

Then inspect EndpointSlice and readiness. In the running scenario, the selector is now right, yet the Pods still return 404 on the readiness probe, so only one cause has been resolved so far.

## 5. Read EndpointSlice: Having Addresses Does Not Mean Ready Backends

### 5.1. Inspect All Slices for the Exact Service

```powershell
kubectl get endpointslices -n shop -l kubernetes.io/service-name=inventory -o yaml
```

A Service can have multiple EndpointSlices covering different port groups or address types. Do not open only the first slice and draw conclusions for the whole Service. Table-formatted address columns also omit full per-endpoint conditions. [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Observed content excerpt (not a manifest to apply):

```yaml
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - 10.42.1.17
    conditions:
      ready: false
      serving: false
      terminating: false
    targetRef:
      kind: Pod
      namespace: shop
      name: inventory-example-a
```

Address `10.42.1.17` has appeared. What needs diagnosing now is why the endpoint is unready, not a complete absence of addresses.

### 5.2. Meaning of Endpoint Conditions

| Condition | How to read for Pod backends |
| --- | --- |
| `ready` | Readiness state published for consumers to pick endpoints |
| `serving` | Ability to serve; helps interpret endpoints even while terminating |
| `terminating` | Endpoint is in its termination lifecycle |

In normal operation, `ready` tracks serving ability and not terminating. An exception exists when the Service sets `publishNotReadyAddresses`; in that case do not rely solely on `ready=true` to infer the Pod passed its probe. [Kubernetes: EndpointSlice conditions](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/#conditions).

An omitted field does not equal `false`: the API definition specifies interpreting an absent `ready` or `serving` as `true`, and an absent `terminating` as `false`. During diagnosis, keep the distinction clear between raw data and consumer interpretation. [Kubernetes API: EndpointConditions](https://github.com/kubernetes/api/blob/master/discovery/v1/types.go).

During rollouts or shutdowns, inspect both Pod `deletionTimestamp` and endpoint conditions. Do not conclude the controller is buggy just because a Pod looked Ready moments ago while its endpoint transitioned during termination.

### 5.3. Observation Table via PowerShell

```powershell
$targetNamespace = 'shop'
$targetService = 'inventory'
$sliceSnapshot = kubectl get endpointslices -n $targetNamespace -l "kubernetes.io/service-name=$targetService" -o json
if ($LASTEXITCODE -ne 0) {
    throw 'Unable to read EndpointSlice; cannot draw conclusions about the backend set yet.'
}
$sliceObjects = @(($sliceSnapshot | ConvertFrom-Json).items)
$endpointRows = @(
    foreach ($slice in $sliceObjects) {
        if ($null -eq $slice) { continue }
        $ports = @(
            foreach ($port in @($slice.ports)) {
                if ($null -eq $port) { continue }
                '{0}:{1}' -f $port.name, $port.port
            }
        ) -join ','
        foreach ($endpoint in @($slice.endpoints)) {
            if ($null -eq $endpoint) { continue }
            [pscustomobject]@{
                Slice = $slice.metadata.name
                AddressType = $slice.addressType
                Pod = $endpoint.targetRef.name
                Addresses = $endpoint.addresses -join ','
                Ports = $ports
                Ready = if ($null -eq $endpoint.conditions.ready) {
                    '<unset>'
                } else { $endpoint.conditions.ready }
                Serving = if ($null -eq $endpoint.conditions.serving) {
                    '<unset>'
                } else { $endpoint.conditions.serving }
                Terminating = if ($null -eq $endpoint.conditions.terminating) {
                    '<unset>'
                } else { $endpoint.conditions.terminating }
            }
        }
    }
)
Write-Output ('Slice count: {0}; endpoint row count: {1}' -f $sliceObjects.Count, $endpointRows.Count)
$endpointRows | Format-Table -AutoSize
```

This table is a point-in-time snapshot. Row counts do not always equal desired replicas: cross-check address types, `targetRef`, and rollout state. `<unset>` is preserved so readers see actual raw data rather than the script coercing it to `false`.

### 5.4. Separate Results That Often Get Lumped Together

| Observed data | Investigation direction |
| --- | --- |
| No slices or slice has no endpoints | Selector, PodIP, named port, Service type, and managing controller |
| Endpoints exist, all `ready=false` | Probes, containers, readiness gates, or terminating state |
| Ready endpoints exist, wrong port | `port`, `targetPort`, named port, and port the app listens on |
| Ready endpoints exist on right Pod/port, client misses them | Discovery namespace, filters, API/RBAC, and cache |
| Ready endpoints exist and client selects them, connection fails | Network path, listener, protocol, and request handling |

Never manually edit a controller-managed EndpointSlice to "fill in addresses". Fix the selector, Pod state, or source configuration; the controller will reconcile data to reflect the real relationship.

## 6. Readiness Branch: Find Which Condition Is Blocking the Pod

### 6.1. Running Differs from Ready

```powershell
kubectl get pods -n shop -l app.kubernetes.io/name=inventory -o wide
kubectl describe pod inventory-example-a -n shop
kubectl logs inventory-example-a -n shop -c app --since=15m
kubectl logs inventory-example-a -n shop -c app --previous
```

Substitute the real Pod and container names. `--previous` is only useful if an earlier container run is retained; having no previous logs does not prove the app is healthy.

In `describe`, read Conditions, per-container statuses, restart counts, active probes, and Events. A multi-container Pod can be held NotReady by a sidecar or custom condition even when the main Spring container is already working.

`readinessGates` add extra conditions to Pod Ready evaluation; if a required condition is absent or false, the Pod can remain NotReady even though containers report ready. [Kubernetes: Pod readiness](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-readiness).

### 6.2. Distinguish Probe Failures from Pre-Probe Failures

| Observation | Causes to examine |
| --- | --- |
| `FailedScheduling` | Insufficient resources, constraints, or scheduling conditions |
| `ImagePullBackOff` | Image/registry/credentials for pulling image |
| `FailedMount` or config key error | ConfigMap, Secret, keys, and mount paths |
| `CrashLoopBackOff`, exit code, OOMKilled | Startup failure, configuration error, or resource limits |
| Probe reports 404 | Wrong path, context path, base path, or unconfigured endpoint |
| Probe reports 401/403 | Security/filter/proxy blocking the probe path |
| Probe reports connection refused | Wrong port, listener not open, wrong bind address, or process not running |
| Probe timeout | Overload, CPU, slow startup, listener, or access path |
| Probe returns unhealthy status | Selected availability or health indicator is down |
| Container ready, Pod Ready=False | Readiness gate, another container, or Pod lifecycle |

Do not fix a Secret mount failure by loosening a Service selector. Do not fix a wrong probe port by raising retry limits on the business client.

### 6.3. Readiness, Liveness, and Startup Have Distinct Purposes

| Probe type | Operational question | Typical reaction on failure |
| --- | --- | --- |
| Readiness | Should this process receive traffic right now? | Keep container running, stop advertising it as a ready backend via normal path |
| Liveness | Is this process stuck in a state a restart can resolve? | May restart the container after failure threshold |
| Startup | Has the application finished its allowed startup phase? | Protects slow startup; exceeding failure threshold can trigger restart |

Kubernetes distinguishes these probes and allows using a startup probe to delay readiness/liveness checks until startup completes. Readiness failure is not by itself a request to restart the container. [Kubernetes: Configure probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

In this scenario, Events may show an illustrative message:

```text
Readiness probe failed: HTTP probe failed with statuscode: 404
```

Combine the fact that the probe calls `/actuator/health/ready` with the application's actual path to confirm a configuration bug, rather than interpreting this 404 as a business error inside a health indicator.

## 7. Right Configuration Example for a Spring Boot Application

Assumes the image already contains a Spring Boot web application with Actuator, listens on HTTP 8080 without a custom context path, and exposes probe endpoints per the configuration below. Choose dependencies/JDK per your project BOM; the image in the manifest is only an illustrative reference to replace with your prepared build.

### 7.1. Application Configuration

```yaml
server:
  port: 8080
management:
  endpoint:
    health:
      probes:
        enabled: true
```

Spring Boot provides `liveness` and `readiness` health groups at `/actuator/health/liveness` and `/actuator/health/readiness`. The probe port must match where those endpoints are actually served. [Spring Boot: Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

### 7.2. Deployment and Service After Fixing

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: inventory
  template:
    metadata:
      labels:
        app.kubernetes.io/name: inventory
    spec:
      containers:
        - name: app
          image: registry.example.internal/inventory:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: inventory
  namespace: shop
  labels:
    app.kubernetes.io/name: inventory
spec:
  selector:
    app.kubernetes.io/name: inventory
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

The Service listens on port 80 and forwards to the Pod's named port `http`, which corresponds to 8080 in this example. Probes go directly to the configured container port, not the Service's port 80.

`containerPort: 8080` declares the port; it does not make the Java process open a listener. Confirm effective `server.port`, bind address, and protocol match the manifest.

`30 × 5 seconds` is a nominal ~150-second startup budget for this example, not a universal default or fit for every app. Choose thresholds from measured startup times and load characteristics, then verify real behavior.

### 7.3. Dedicated Management Port and Blocked Probes

If the application uses a separate management port, verify the exact port/path and avoid a state where management is green while the business listener is broken. Spring Boot provides `management.endpoint.health.probes.add-additional-paths=true` to expose `/livez` and `/readyz` on the main server port when appropriate for the chosen release. [Spring Boot: probe paths](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

If security or a proxy blocks probes, adjust policy for the exact health paths needed. Do not expose all management endpoints or disable application authentication just to fix a 401 response.

Do not configure a probe check with a circular dependency on the very Service waiting for the Pod to become ready. A probe path must reflect the instance's own health rather than routing through a backend set that only opens after the probe succeeds.

## 8. Kubernetes Has Ready Backends, Yet Spring Still Sees No Instances

Enter this branch only after confirming EndpointSlices for the right Service, Pod/port, and conditions. If no real ready backends exist, tweaking filters or raising client retries will not create a capable backend.

### 8.1. Determine Which Path the Application Uses to Call

| Call path | Where the target is chosen |
| --- | --- |
| Plain HTTP client calling Service DNS | DNS and Kubernetes Service networking mechanism |
| `@LoadBalanced` client using DiscoveryClient | Instance list and Spring-side supplier/filter/cache chain |
| Spring Cloud Kubernetes LoadBalancer in `POD` mode | Relies on instances provided by DiscoveryClient |
| Spring Cloud Kubernetes LoadBalancer in `SERVICE` mode | Selects the Service; backend path still relies on Service mechanism |

Spring Cloud Kubernetes documents `POD` and `SERVICE` modes for LoadBalancer integration. Switching to `SERVICE` does not fix a broken selector or turn an unready Pod into a ready app. [Spring Cloud Kubernetes: LoadBalancer](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

A URL like `http://inventory` may be resolved via DNS by a plain client or interpreted as a service id by a LoadBalancer-enabled client filter. Inspect the exact bean/client in use, not just the URL string.

### 8.2. Cross-Check Scope and Discovery Data

| Check item | Possible mismatch |
| --- | --- |
| Namespace | Client searches a namespace other than `shop` |
| Service id | Name called by client differs from the Service name returned by discovery |
| Discovery labels/filters | Service exists but is excluded from the selected set |
| API used for endpoints | Client reads legacy Endpoints while operator only checks EndpointSlice, or vice versa |
| RBAC and credentials | Client hits 401/403, LIST/WATCH failures, or cache init failures |
| Cache and watch | Data hasn't converged, watch/reconnect fails, or cache is stale |
| Instance port/protocol | Wrongly selects management port, HTTP/HTTPS, or non-business port |
| LoadBalancer-side filter | Discovery list has instances, but downstream layer filters them all out |

Example discovery scope for a release supporting these properties:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - shop
        use-endpoint-slices: true
        include-not-ready-addresses: false
```

Verify the right starter, client, and BOM before applying. `use-endpoint-slices` selects the EndpointSlice path over Endpoints in supporting implementations; API permissions must match that choice. [Spring Cloud Kubernetes: Common application properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

Endpoints is the legacy API marked deprecated by Kubernetes as of v1.33. If your current client still uses it, inspect it to verify the exact data the client reads, while keeping in mind the two APIs are not always identical views. [Kubernetes: Endpoints deprecated](https://kubernetes.io/docs/concepts/services-networking/service/#endpoints-deprecated).

```powershell
kubectl get endpoints inventory -n shop -o yaml
```

An API read permission error in `checkout` does not make EndpointSlices vanish in the cluster. If the operator sees valid slices while the client gets Forbidden, fix the client's permissions; do not edit `inventory`'s selector to fix a 403 error.

### 8.3. Do Not Mask Symptoms by Ignoring Readiness

`spring.cloud.kubernetes.discovery.include-not-ready-addresses=true` may allow discovery to include unready addresses; the documentation mentions use cases like observing instance health. This flag neither fixes probes nor proves an instance is eligible for business requests. [Spring Cloud Kubernetes: DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Similarly, `Service.spec.publishNotReadyAddresses=true` changes how backends are published and causes EndpointSlice `ready` semantics to be handled differently from the normal case. It may serve an intentional bootstrap/peer-discovery design, not as a quick fix for every empty Service.

Likewise, do not expect changing `spring.application.name`, adding discovery annotations, or restarting all clients to fix a Kubernetes selector. Act only on the layer that actually has the discrepancy.

## 9. Connection to ConfigMap, Secret, and Health States

A configuration change can make Pods unready even when the Service itself did not change:

| Change or error | Evidence to look for |
| --- | --- |
| `server.port` overridden | Effective listener port in logs/config differs from probe and targetPort |
| Actuator path/context changed | Probe calls the old path and gets 404 |
| Management moved to separate port | Probe points at business port while health is only exposed on management port |
| Missing Secret/key or invalid credentials | Mount, binding, initialization, or connection errors in application flow |
| Config source fails to load | Startup/validation failure or Pod uses unexpected values |
| Refresh applied inconsistently | Replicas have differing config revisions and readiness states |
| Health group pulls in a shared dependency | Multiple Pods drop out simultaneously when that dependency has issues |

Read config version, non-sensitive properties, and errors needed to diagnose; never print Secrets, full Environments, or credentials into support logs.

Do not use aggregate health for readiness/liveness without inspecting the indicators inside. By default Spring Boot does not add external health indicators to the two specialized probe groups; including a dependency in readiness should be a deliberate business decision. Liveness should not depend on a shared external system whose failures cannot be solved by restarting the instance. [Spring Boot: Checking External State With Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes.external-state).

If all instances depend on the same database and get marked unready together, evaluate what functionality the application can still safely serve. Never strip checks or force `Ready=True` without understanding the service contract; nor trigger mass restart loops simply because an external dependency is slow.

## 10. Distinguish Endpoint Failures from Port and Network Failures

Once endpoints are ready, still verify real requests:

| Situation | Distinguishing clue |
| --- | --- |
| Service `port` and client port mismatch | Client calls a port the Service does not expose |
| Named `targetPort` absent on Pod | Backend port cannot be mapped as intended |
| Wrong numeric `targetPort` | Endpoint may still hold an address, but connections to the wrong port fail |
| App binds only to loopback | A localhost check succeeds, while the PodIP path is not equivalent |
| HTTP sent to HTTPS listener or vice versa | Backends exist, but protocol mismatches |
| NetworkPolicy/CNI/service proxy | Backends have right data, but the network path from caller cannot reach them |
| Ingress/gateway configured differently | Requests via ingress fail while an internal path already succeeded |

Not every timeout is caused by empty endpoints. Once selector/readiness data is verified, move on to checking ports, listeners, and network paths per evidence. [Kubernetes: Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/).

### Direct Check Against One Pod with Clear Limitations

When permitted to use `port-forward`, in one terminal window:

```powershell
kubectl port-forward -n shop pod/inventory-example-a 18080:8080
```

In another window:

```powershell
curl.exe --max-time 5 --include http://127.0.0.1:18080/actuator/health/readiness
```

This test can help distinguish 404, security blocks, or failing health on the chosen instance. It tunnels through the API server and does not test the full kubelet-to-PodIP path or the Service path used by `checkout`.

Success via `port-forward` is not enough to conclude NetworkPolicy, bind address, or Service routing are right. Follow up by testing from the actual caller source inside the cluster using approved diagnostic tools; minimal app images may omit `curl`, and you do not need to install extra tools into containers just to bypass that limitation.

## 11. Practice Two Consecutive Faults in a Lab Environment

### 11.1. Preparation

Use a test namespace, a Spring Boot image with Actuator, and a prepared internal test client. Keep managed manifest sources and appropriate read permissions. Values in this article are examples, not manifests to apply directly to production.

Start from the working template in section 7, then create a lab revision with two discrepancies:

1. Service selects `app=inventory` while Pods carry `app.kubernetes.io/name=inventory`.
2. Readiness probe calls `/actuator/health/ready` instead of `/actuator/health/readiness`.

Record changes in the lab's managed source so you know the exact revision being observed.

### 11.2. Observe Each Stage

| Stage | Selector matches Pods? | Expected state to verify | Conclusion |
| --- | --- | --- | --- |
| Both faults active | No | No matching backend addresses; Pods also have separate readiness failure | Cannot just increase client retries |
| Fix selector only | Yes | Addresses may appear, but `ready=false`; probe still gets 404 | Pod selection fixed; traffic eligibility not fixed yet |
| Also fix readiness path | Yes | Probes pass, Pods Ready, endpoints published properly | Continue checking the real call path |
| Kubernetes healthy, client filters wrong namespace | Yes | Ready endpoints in `shop`, client still lacks expected instances | Shift to discovery branch |
| Fix client scope if confirmed wrong | Yes | Instance list and business requests recover | Sufficient evidence across relevant layers |

Read results from the real lab cluster rather than treating the table as a guarantee of instant updates. Controllers, probes, and clients have independent sync cycles.

### 11.3. Additional Useful Discriminating Exercises

Make each change independently and then restore the working state:

- Add one non-matching selector label to observe the effect of AND semantics.
- Point the probe port to a port with no listener to distinguish `connection refused` from 404.
- Simulate a controlled slow startup to evaluate the startup probe.
- Inspect a Pod with a sidecar/readiness gate in a supporting environment to see that `Running` is not enough.
- Keep endpoints ready while changing a numeric `targetPort` in the lab to see that connection failure is not the same as readiness failure.

Never force readiness, manually edit controller-managed slices, or open all API permissions just to make a check appear green. After each round, verify both recovery state and valid business requests.

## 12. Incident Closure Criteria and Quick Diagnostic Workflow

### 12.1. Evidence Confirming Recovery

1. Live Service is in the right namespace and its selector matches the right Pod set.
2. Required serving replicas reach Pod Ready; probe failures are explained and fixed.
3. All relevant EndpointSlices show proper addresses, ports, and conditions; terminating Pods follow expected lifecycle behavior.
4. Spring client receives and selects the expected instance set if client-side discovery is used.
5. Requests from the real caller traverse the right port/protocol and fulfill business functionality.
6. Rollouts or newly created Pods also pass, not just pre-existing connections/caches.
7. No bypassed readiness, excessive permissions, or live hotfixes contradicting desired state remain in place.

Endpoint row count does not have to equal one simple replica number in every phase. You must be able to account for existing addresses, versions, and states while meeting the operational serving instance target.

### 12.2. Short Decision Sequence

```text
Does the Service have the right name/namespace and designed type?
  → Has selector: does the live selector match the right Pods?
  → Matching Pods exist: what are PodIP and Pod Ready?
  → EndpointSlice: no addresses, not ready, or ready?
  → Not ready: probes, containers, readiness gates, or terminating?
  → Ready: do port/listener, discovery data, and network path match?
  → After fix: do the real caller and new Pod lifecycles keep succeeding?
```

If selector/Pods are right yet slices still fail to converge after a reasonable observation window, check owner references, `endpointslice.kubernetes.io/managed-by`, related events, and controllers with platform administrators. Do not assume every slice is created by the same controller.

A useful incident report clearly states the symptom, observation points, proven root cause, applied change, and final verification. In this lesson's scenario: the selector error dropped the matched Pod set; after fixing it, the readiness path error kept backends unready; only after fixing both and verifying the call path from `checkout` can the incident be closed.
