# Reconciling DiscoveryClient Results with Cluster State

In the **Service Discovery** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson shows how to verify the data returned by Spring Cloud DiscoveryClient against actual Kubernetes cluster state. The goal is to account for every service ID, every address, and every port, while identifying discrepancies caused by discovery scope, filters, readiness, RBAC permissions, or update latency.

Seeing a Service with `kubectl` is not enough to prove the application must discover that Service. Similarly, seeing a `ServiceInstance` is not enough to prove an HTTP call will succeed. Proper reconciliation places all observations in the same cluster, namespace, configuration, and time window.

After this lesson, you will be able to:

- Distinguish the service ID list, instance list, and service connection status.
- Trace the relationship Service → selector → Pod → EndpointSlice.
- Compare host and port according to the application's exact discovery mode.
- Identify valid discrepancies when Pods are unready, terminating, or rolling out.
- Diagnose missing data, stale data, and insufficient read permissions before rushing to alter configuration.

The addresses, Pod names, and results in this lesson are illustrative. Only run practice commands in your own environment; this lesson does not claim to have accessed or tested a specific cluster.

## 1. Three distinct questions that must be verified separately

Spring Cloud provides two basic observation calls through `DiscoveryClient`:

```java
List<String> serviceIds = discoveryClient.getServices();
List<ServiceInstance> instances = discoveryClient.getInstances("catalog-api");
```

These two calls answer two questions:

| Observation | Question answered | What is not yet proved |
| --- | --- | --- |
| `getServices()` | Which service IDs is the client listing? | Whether each Service has usable endpoints. |
| `getInstances(serviceId)` | Which instances is the client returning for the requested name? | Whether network connectivity and application protocol work. |
| Calling the app from the actual consumer | Do the network path and specific request succeed? | Whether every instance is healthy or the discovery list is fully up to date. |

On the Kubernetes side, observations also have limits:

- A Service existing proves the Service object exists in the API; it does not prove ready target Pods exist.
- A Pod in `Running` phase does not mean its `Ready` condition is `True`.
- An EndpointSlice describes endpoints with ports and conditions; it is not the result of a recently executed HTTP request.
- An operator account's API read permissions do not represent the application ServiceAccount's read permissions.

Therefore, never use a single result as a conclusion for the entire discovery and service-calling chain.

## 2. Data model for reconciliation

For a standard Service with a selector, the data flow can be visualized as follows:

```text
Service.metadata.name, namespace, labels
                   |
                   | spec.selector selects Pods in the same namespace
                   v
Pod labels, address, readiness, termination state
                   |
                   | Kubernetes controller updates endpoint data
                   v
One or more EndpointSlices of the Service
                   |
                   | client scope, RBAC, filters, read mode, and cache
                   v
DiscoveryClient.getServices() / getInstances(serviceId)
                   |
                   | caller instance selection, caching, and connections
                   v
Application call, optionally through Spring Cloud LoadBalancer
```

This is a diagnostic model. A DiscoveryClient implementation may use Endpoints or EndpointSlices, read directly or use an informer/cache. An HTTP DiscoveryServer model also introduces an intermediate component. Identify the real path before selecting resources to reconcile.

Certain Service types follow different paths:

| Deployment type | What to adjust when reconciling |
| --- | --- |
| Standard Service with selector | Check selector, matching Pods, and Kubernetes-managed endpoint data. |
| Headless Service with `clusterIP: None` | Do not expect a ClusterIP for comparison; check endpoint addresses and how the client maps them. |
| Selectorless Service | Endpoints may be managed manually; do not assume selector-matched Pods exist. |
| `ExternalName` | Target references an external DNS name without selector-generated Pods or EndpointSlices; verify client support and whether this type is enabled. |

In the main exercise, we use a standard Service with a selector to focus on reconciliation.

## 3. Lock down context before comparing

### 3.1. Confirm the cluster and namespace of operator commands

```bash
kubectl config current-context
kubectl config view --minify -o jsonpath='{.contexts[0].context.namespace}'
kubectl -n commerce get service catalog-api
```

An empty namespace output in kubeconfig does not mean resources live in an empty-named namespace. When unspecified, `kubectl` uses the default namespace. During reconciliation, always pass `-n commerce` explicitly to avoid confusion.

On the application side, record at minimum:

- Whether the application runs inside the cluster or out-of-cluster via kubeconfig.
- The Pod's namespace and the namespace scope DiscoveryClient is configured to discover.
- Whether a direct Kubernetes DiscoveryClient, HTTP DiscoveryClient, or CompositeDiscoveryClient is answering calls.
- Active label filters or filter expressions.
- Port selection rules and unready-endpoint policy.

An application deployed in `frontend` can be configured to read Services in `commerce`, multiple namespaces, or only its own namespace. Never infer discovery scope solely from the calling Pod's namespace.

### 3.2. Reconcile against the actual running configuration

Config files in source code do not always match the Pod's active configuration. Environment variables, profiles, startup arguments, ConfigMaps, or other sources can override values.

Within this module's scope, ConfigMaps and Secrets can supply configuration, and Configuration Watcher can participate in change notifications when configured. However, a changed configuration source does not prove the DiscoveryClient bean was recreated or received every new value. Verify the configuration lifecycle of that specific deployment.

Record only values needed for diagnosis, such as namespaces, filters, and endpoint mode. Never print the entire environment, Secrets, ServiceAccount tokens, or kubeconfig just to prove configuration.

### 3.3. Timestamp every observation

Kubernetes continuously changes state during rollouts, scaling, or Pod failures. A `kubectl` snapshot at 10:00:00 and a DiscoveryClient log at 10:00:10 can reflect two different valid states.

Record the start and end times of data collection. You may note `resourceVersion` to identify object versions, but do not treat it as a wall-clock timer or assume separate reads of Service, Pods, and EndpointSlices form an atomic transaction.

## 4. Collecting cluster data following real relationships

### 4.1. Read the Service before selecting Pods

```bash
kubectl -n commerce get service catalog-api -o yaml
```

Suppose the key part of the output is:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: commerce
  labels:
    app.kubernetes.io/part-of: commerce
    discovery-enabled: "true"
spec:
  type: ClusterIP
  clusterIP: 10.96.132.40
  publishNotReadyAddresses: false
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
```

Fields to record:

| Field | Illustrative value | Meaning during reconciliation |
| --- | --- | --- |
| `metadata.name` | `catalog-api` | Service name used as lookup key. |
| `metadata.namespace` | `commerce` | Distinguishes from same-named Services in other namespaces. |
| `metadata.labels` | `discovery-enabled: "true"` | May determine whether the Service passes discovery filters. |
| `spec.selector` | `app: catalog` | Selects Pods; distinct from the Service's own labels. |
| `spec.clusterIP` | `10.96.132.40` | Virtual address of the Service, not a Pod address. |
| `ports[].port` | `80` | Service port when routing through the Service address. |
| `ports[].targetPort` | `8080` | Target endpoint port; this example uses a numeric value. |

If the Service has multiple ports, record each port's name, protocol, and port pair. Do not take the first port in the list and assume the client always selects it.

### 4.2. Use the Service's actual selector to list Pods

With `app: catalog` as the selector in the example:

```bash
kubectl -n commerce get pods -l app=catalog -o wide
```

Suppose the observed data is:

| Pod | Pod IP | Phase | `Ready` | Terminating |
| --- | --- | --- | --- | --- |
| `catalog-a` | `10.244.2.17` | Running | True | No |
| `catalog-b` | `10.244.3.22` | Running | False | No |

Listing Pods shows readiness columns and overall status. When you need the cause, inspect the actual Pod details:

```bash
kubectl -n commerce describe pod catalog-b
kubectl -n commerce get pod catalog-b -o yaml
```

The Pod names here are illustrative; substitute the names returned by the list command. Check readiness probes, Pod conditions, events, and `deletionTimestamp` instead of looking only at `Running`.

`app: catalog` must come from the Service's selector. Never guess the selector from `catalog-api`, and never assume Service labels are also the Pod labels.

### 4.3. Read all EndpointSlices belonging to the Service

```bash
kubectl -n commerce get endpointslices \
  -l kubernetes.io/service-name=catalog-api -o yaml
```

A Service can be associated with multiple EndpointSlices. Examine all matching slices in the same namespace, not just the first slice or a slice name remembered from a previous deployment.

Abbreviated illustrative data of one slice:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: catalog-api-example
  namespace: commerce
  labels:
    kubernetes.io/service-name: catalog-api
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - 10.244.2.17
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      namespace: commerce
      name: catalog-a
  - addresses:
      - 10.244.3.22
    conditions:
      ready: false
      serving: false
      terminating: false
    targetRef:
      kind: Pod
      namespace: commerce
      name: catalog-b
```

This is an example of inspecting output, not a manifest to apply to controller-managed resources. When endpoint data is wrong, look first at the selector, Pods, readiness, or endpoint manager.

If the implementation uses the legacy Endpoints API, inspect the exact resource it actually consumes:

```bash
kubectl -n commerce get endpoints catalog-api -o yaml
```

With Endpoints, distinguish ready addresses in `subsets[].addresses` from unready addresses in `subsets[].notReadyAddresses`, along with each subset's ports. Do not force Endpoints and EndpointSlice output to match line-for-line; the two APIs differ in grouping model, expressiveness, and limits.

Line continuation with `\` in the illustrative commands targets Bash-style shells. In PowerShell, write each command on a single line.

## 5. Capturing a snapshot from DiscoveryClient

In an application that already has the Kubernetes DiscoveryClient dependency and proper cluster access configuration, you can use the following startup probe for observation:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.boot.ApplicationRunner;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DiscoverySnapshotConfiguration {

    @Bean
    ApplicationRunner discoverySnapshot(DiscoveryClient discoveryClient) {
        return args -> {
            String serviceId = "catalog-api";
            Instant startedAt = Instant.now();

            System.out.println("snapshot.startedAt=" + startedAt);
            System.out.println("client.type="
                    + discoveryClient.getClass().getName());

            List<String> serviceIds = discoveryClient.getServices();
            serviceIds.stream()
                    .sorted()
                    .forEach(id -> System.out.println("serviceId=" + id));

            List<ServiceInstance> instances =
                    discoveryClient.getInstances(serviceId);

            System.out.println("lookup.serviceId=" + serviceId);
            System.out.println("lookup.instanceCount=" + instances.size());

            for (ServiceInstance instance : instances) {
                System.out.printf(
                        "instance serviceId=%s host=%s port=%d secure=%s%n",
                        instance.getServiceId(),
                        instance.getHost(),
                        instance.getPort(),
                        instance.isSecure());
            }

            System.out.println("snapshot.finishedAt=" + Instant.now());
        };
    }
}
```

This probe does not proactively send network requests to the target service. `secure` is metadata supplied by the client for the instance, not proof that a TLS handshake succeeded.

The probe also runs only once at application startup. To inspect data after a rollout, take a fresh snapshot through your project's controlled diagnostic tooling; do not keep using stale startup logs to represent current state. Never expose a public diagnostic endpoint just to dump all discovery data.

Notes when reading the logs:

- The class name may be a proxy or CompositeDiscoveryClient; the `client.type` line is an investigative starting point, not always the full underlying client identity.
- In the HTTP DiscoveryClient model, data may come from DiscoveryServer and its cache. Inspect the server side querying Kubernetes when evaluating latency or read permissions.
- Calling `getServices()` and `getInstances()` does not produce an atomic snapshot; the cluster can change in between.
- Instance metadata depends on implementation and configuration. Do not assume a specific namespace or pod-name key is always present, and do not dump all metadata by default.

## 6. Comparing the right host and port

### 6.1. Distinguish endpoint addresses from Service addresses

In the example:

```text
Service address: 10.96.132.40:80
Pod endpoint:    10.244.2.17:8080
```

Both address pairs can be valid on different paths. The Service address uses `spec.ports[].port`; the endpoint address in the example uses the target port published in EndpointSlice.

If DiscoveryClient returns endpoint-level instances, an illustrative output might be:

```text
instance serviceId=catalog-api host=10.244.2.17 port=8080 secure=false
```

Do not assume the port is wrong just because the Service declares `port: 80`. Determine whether the client returns endpoint-level or Service-level instances before choosing the reference baseline for comparison. A mode returning Service addresses or DNS must be compared against the Service's corresponding address and port; do not assume every implementation supports every mode.

Spring Cloud LoadBalancer can use the instance list to select targets. If it receives Pod IPs and endpoint ports, using ClusterIP as the sole comparison baseline creates false alarms.

### 6.2. Multi-port Services and named targetPort

Suppose a Service defines:

```yaml
ports:
  - name: http
    port: 80
    targetPort: web
  - name: management
    port: 9090
    targetPort: management
```

`targetPort` here is a name, not a numeric port you can directly compare with `ServiceInstance.getPort()`. Kubernetes maps the name to the matching container port. Inspect port data in EndpointSlice, Pod configuration, and the port-selection rules of the active implementation.

During diagnosis, note whether the client picks the business port or the management port. Discovering the right Pod while picking the management port can still make business calls fail. Do not alter the Service merely so two numbers in different layers look alike.

### 6.3. Normalizing the unit of comparison

For single-namespace, single-TCP-port, endpoint-level instances, use the set of `(address, port)` pairs as the basic unit. When distinguishing multiple target types, include namespace, Service, protocol, and address family.

Avoid comparisons that lead to false conclusions:

- Pod count equals instance count: does not hold across all readiness configs, dual-stack setups, endpoint modes, or aggregation rules.
- EndpointSlice count equals instance count: one slice can hold many endpoints and one Service can span many slices.
- IP string equals DNS name: clarify representation and resolution context first.
- Concatenating host and port arbitrarily with `:` and parsing back: easily breaks on IPv6 addresses; keep host and port as separate fields when comparing.

When merging data from multiple slices, deduplicate endpoints using an appropriate key. Also record the raw item count if you need to catch an implementation returning duplicate entries. Using sets for comparison should not hide duplication bugs.

## 7. How readiness determines the expected endpoint set

### 7.1. Computing the expected set under the active policy

With the data from section 4, suppose the illustrative deployment has these settings:

- Uses endpoint-level instances.
- Accepts only ready addresses.
- Selects the endpoint's `http` port.
- Has no additional filter excluding `catalog-api`.
- Data has converged after changes.

The expected address set is:

```text
E_cluster = {(10.244.2.17, 8080)}
```

Pod `catalog-b` is `Running`, yet its endpoint has `ready: false`, so it does not belong in the expected set under the assumed policy. A list with only one instance is not automatically a missing-data bug.

If configured to include unready addresses and the implementation supports it, the expected set will differ. State the policy explicitly before using counts as verification criteria.

### 7.2. Do not equate every status condition

| Field or state | Meaning to evaluate |
| --- | --- |
| Pod `phase: Running` | Pod is in running phase; insufficient to conclude it is ready for traffic. |
| Pod `Ready` condition | Pod-level readiness state; check probes and readiness gates if present. |
| EndpointSlice `ready` | Endpoint readiness signal per API semantics and Service configuration. |
| EndpointSlice `serving` | Serving info tied to endpoint state, useful when evaluating terminating endpoints. |
| EndpointSlice `terminating` | Indicates whether the endpoint is currently terminating. |

A condition may be absent or undefined. Never equate a missing field with `false` without checking the API specification and how your implementation interprets it.

`Service.spec.publishNotReadyAddresses` also changes how unready addresses are published. When computing expectations, read this field instead of assuming `ready` in EndpointSlice is always a direct mirror of the Pod's `Ready` condition.

For terminating Pods, inspect timestamps, `deletionTimestamp`, endpoint conditions, and client policies together. Do not rigidly assume an endpoint vanishes from every cache the exact instant a Pod starts terminating.

## 8. Computing Missing and Extra from two observation sets

After normalizing data within the same context, define:

```text
E_cluster   = expected endpoint set under the chosen policy
E_discovery = instance set just returned by DiscoveryClient

Missing = E_cluster - E_discovery
Extra   = E_discovery - E_cluster
```

In the one-Ready-endpoint example:

| `E_discovery` | `Missing` | `Extra` | Initial interpretation |
| --- | --- | --- | --- |
| `{(10.244.2.17,8080)}` | Empty | Empty | Matches within this snapshot and policy. |
| Empty | `{(10.244.2.17,8080)}` | Empty | Check filters, namespace, read permissions, port selection, and sync delay. |
| Contains both Pod IPs | Empty | `{(10.244.3.22,8080)}` | Check not-ready policy or stale data before concluding a bug. |
| Contains only `(10.96.132.40,80)` | Do not compare directly | Do not compare directly | Verify address mode first; you may be comparing two different layers. |

`Missing` and `Extra` are investigative signals. They are meaningful only after agreeing on how the expected set is built. If one set contains Pod IPs while the other contains a Service address, set subtraction still works mathematically yet yields an invalid diagnostic conclusion.

For `getServices()`, perform a separate comparison on the set of service IDs permitted after scope and filters. A Service appearing in the name list with no Ready endpoints can legitimately yield an empty instance list without contradiction.

Conversely, a name absent from `getServices()` is insufficient to predict direct lookup behavior across every implementation. Check `getInstances(serviceId)` separately when investigating real behavior.

## 9. Why can application observations lag behind the cluster?

Multiple update intervals exist:

```text
Pod state changes
    -> controller updates endpoints
    -> watch, informer, or discovery query receives data
    -> discovery cache updates
    -> LoadBalancer-path cache, if any, updates
    -> next request selects a target
```

Do not assume a universal sync deadline like "always instant" or "always 30 seconds" across deployments. Latency depends on implementation, configuration, API server connectivity, and active caches.

When investigating a rollout, you can observe live changes:

```bash
kubectl -n commerce get pods -l app=catalog -w
kubectl -n commerce get endpointslices \
  -l kubernetes.io/service-name=catalog-api -w
```

Run watch commands in separate terminal sessions and stop them once sufficient data is collected. Align observation times with fresh DiscoveryClient snapshots instead of comparing an old startup log against live changing cluster data.

If results fail to converge after a delay consistent with configuration, check watch error logs, reconnects, informers, permission errors, or API server access failures. A successful personal `kubectl get` does not rule out those errors inside the application.

## 10. Verifying RBAC under the exact identity

Suppose the application uses ServiceAccount `storefront` in the `commerce` namespace. Someone with appropriate impersonation permissions can check a subset of read permissions:

```bash
kubectl auth can-i list services \
  --as=system:serviceaccount:commerce:storefront -n commerce

kubectl auth can-i list endpointslices.discovery.k8s.io \
  --as=system:serviceaccount:commerce:storefront -n commerce

kubectl auth can-i watch endpointslices.discovery.k8s.io \
  --as=system:serviceaccount:commerce:storefront -n commerce
```

Select resources and verbs according to the implementation. If the client reads Endpoints, check corresponding permissions for Endpoints; if it performs `get` or watches Services, check those permissions too. The commands above are examples, not an exhaustive RBAC list for every configuration.

Distinguish three possibilities:

1. The API server returns resources, yet the application's filter intentionally excludes them.
2. The API server denies access due to missing permissions.
3. The application cannot reach the API server due to networking, authentication, or address configuration.

These three cases have different fixes. Never grant cluster-wide permissions simply because discovery results are empty; first identify the exact missing namespace, resource, and verb. Client-side label filters do not shrink permissions granted by RBAC, nor do they grant additional read permissions.

## 11. Symptom-based diagnostic table

| Symptom | What to verify first | Next step |
| --- | --- | --- |
| `kubectl` sees Service yet `getServices()` does not | Same cluster, namespace, client, and filter config? | Check Service labels, expressions, ServiceAccount permissions, and effective config. |
| Service ID exists yet instances are empty | Does the Service have matching Ready endpoints? | Inspect selector, Pods, slices or Endpoints, and readiness policy. |
| Fewer instances than `Running` Pods | Are some Pods unready or terminating? | Compare endpoint conditions and client policy instead of counting Pods alone. |
| Instances use Pod IPs while Service has another ClusterIP | Which addressing mode is active? | Compare against endpoints when the client returns endpoint addresses. |
| Port differs from `Service.port` | Does the instance represent the Service or an endpoint? | Inspect endpoint ports, named targetPorts, and port-selection rules. |
| Old Pod IP still appears after rollout | Is the snapshot fresh and has data converged? | Inspect watches, caches, and discovery update errors; also check LoadBalancer cache. |
| Unready addresses are also returned | Did the client enable it, or does Service publish not-ready? | Reconcile policies before treating it as a bug. |
| Unexpected names or addresses appear | Multiple namespaces, duplicate Service names, or multiple DiscoveryClients? | Separate data sources and document namespaces and aggregation logic. |
| DiscoveryClient matches yet requests still fail | Which instance failed and from which calling Pod? | Check network path, NetworkPolicy, port, protocol, TLS, and app behavior. |
| Only the app fails API reads while personal `kubectl` works | Are both using the same identity? | Inspect the application's ServiceAccount, RBAC, and authentication. |

With identically named Services across multiple namespaces, a plain single-name `serviceId` may not suffice to express intent. Aggregation or disambiguation depends on the implementation and multi-namespace configuration. Never assume the client automatically picks the right business namespace just because objects share a name.

## 12. From accurate data to successful calls

Once `E_discovery` matches the expected set, test the call path from the actual consumer. A Pod in another namespace may face different network policies; a test command from a workstation also takes a different network path than an in-cluster application request.

If the application uses Spring Cloud LoadBalancer, identify the target actually chosen by live calls. An accurate DiscoveryClient list does not guarantee another cache has received the update, nor does it guarantee the call used the right port and protocol.

Separate the pieces of evidence:

| Evidence | Valid conclusion |
| --- | --- |
| Service and endpoints are accurate | Kubernetes data represents the intended target. |
| DiscoveryClient matches expected endpoints | The inspected discovery path reflects accurate data in that snapshot. |
| TCP connection from caller Pod succeeds | Connectivity to the tested host and port worked at test time. |
| Business request succeeds | Network path, protocol, and handling for that specific request worked. |

A readiness probe is a traffic-routing signal, not a substitute for full business testing. Conversely, a request failing due to authentication does not prove an endpoint was wrongly discovered.

Reconciliation also clarifies which components are truly needed. If an application only calls a Service via static DNS, it may not need Kubernetes DiscoveryClient or LoadBalancer just to list resources. When dynamic discovery is used, monitor both data accuracy and post-change convergence.

## 13. Practice lab with expected outcomes

Practice in a test namespace with the `catalog-api` Service, two selector-matching Pods, and an observer application granted the necessary read permissions. Never alter readiness in a production environment just to stage an illustrative test.

### Step 1: Capture steady state

- Inspect the Service, all related EndpointSlices, and Pods matched by the selector.
- Record cluster, namespace, readiness policy, chosen port, and timestamp.
- Take fresh snapshots of `getServices()` and `getInstances("catalog-api")`.

**Expectation:** in endpoint mode picking only Ready endpoints and a defined port, the host–port pairs from the client match the expected endpoint set after convergence.

### Step 2: Make one Pod unready in a controlled test

Use the test workload's mechanism to fail readiness on one Pod. Keep the selector unchanged and verify the Pod can remain `Running` while `Ready=False`.

**Expectation:** endpoint conditions update; when policy requires Ready and data converges, that Pod no longer belongs to the policy's usable instance set. The Service does not necessarily vanish from the service ID list.

### Step 3: Observe a rollout or scale event

Perform a change permitted in the test environment. Watch Pods and endpoints, then capture timestamped DiscoveryClient snapshots.

**Expectation:** a transition window may occur. Once the system stabilizes, the old Pod's instance leaves the expected set and new instances appear per readiness and client policy.

### Step 4: Create an intentional discrepancy via filter

In test configuration, apply a label filter that does not match the Service's labels and deploy through the standard workflow. Keep workloads unchanged.

**Expectation:** resources and endpoints remain in the cluster, yet discovery output on the filtered path changes. This illustrates distinguishing configuration-excluded data from data that does not exist in Kubernetes.

### Step 5: Restore and document conclusions

Restore test environment configuration, readiness, and replica counts per team procedure. Confirm data has converged, then record results using this template:

```text
Cluster/context:
Observed namespace:
Client/implementation:
Data collection time window:
Namespace scope and filters:
Address model and chosen port:
Readiness policy:
Expected endpoint set:
Observed instance set:
Missing:
Extra:
Call outcome from consumer, if any:
Root cause of discrepancy and evidence:
```

Never write "DiscoveryClient is working" simply because one service ID or one IP appeared. Conclusions must tie back to the observed scope, policy, and timestamp.

## 14. Knowledge check

**If a Service exists yet `getInstances()` is empty, is it always a library bug?**

No. The Service may match no Pods, lack Ready endpoints, lack a matching port, or fail client-side filters. Namespace, permissions, and update timing must also be checked.

**Why not treat the `Running` Pod count as the mandatory instance count?**

`Running` does not mean `Ready`. In addition, endpoint mode, address family, ports, and aggregation rules can yield different counts. Compare valid addresses under an explicit policy.

**DiscoveryClient returns `10.244.2.17:8080`, while the Service is `10.96.132.40:80`. Is this wrong?**

Not enough information yet. If instances represent endpoints, Pod IP and endpoint port are the right comparison values. If the client is expected to return Service addresses, use a different baseline. Identify the addressing mode first.

**Does a personal `kubectl` command reading data prove the Pod has sufficient RBAC?**

No. The two may use different identities and access configurations. Verify the real ServiceAccount along with the resources and verbs used by the implementation.

**If the instance set matches endpoints, does that prove requests will succeed?**

No. Separately verify the call path from the consumer, ports, protocols, networking, and application handling. Discovery reconciliation proves accuracy of observed data within a specific context.

By the end of this lesson, you should be able to trace each instance from client configuration back to the Service, endpoints, and associated workloads, or explain why a special case does not follow normal Pod relationships. A valuable reconciliation report always states expected data, actual data, discrepancies, and actionable evidence.
