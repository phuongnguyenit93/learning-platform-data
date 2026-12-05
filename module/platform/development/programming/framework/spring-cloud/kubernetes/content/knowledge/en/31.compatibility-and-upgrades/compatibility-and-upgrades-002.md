# Checking Compatibility With the Kubernetes API Version

## Objective and Real-World Scenario

A Spring Boot application still starts after a Kubernetes cluster upgrade, yet `DiscoveryClient` returns an empty list, Configuration Watcher stops receiving changes, or the client continuously reopens its watch. To conclude whether there is a compatibility issue, you must know **which API the application calls, with which client, under which identity, and what the expected behavior is**.

In the **SPRING_CLOUD_KUBERNETES** module, the verification scope covers discovery, reading ConfigMaps/Secrets, Spring Cloud LoadBalancer, Configuration Watcher, and Pod observation operations that the application actually enables. There is no need to grant permissions for or test every Kubernetes resource for an application that uses only a subset of these features.

After this lesson, you will be able to:

- Distinguish between cluster version, API resource version, and Java client version.
- Inventory the APIs used by the active Spring Cloud Kubernetes configuration.
- Verify API server discovery, ServiceAccount permissions, and actual requests.
- Distinguish removed APIs from authentication, RBAC, schema, or watch errors.
- Establish sufficient evidence to decide whether to deploy to the target cluster.

The command examples use PowerShell and `kubectl`. The namespace `compat-lab`, the calling application `catalog-client`, and the target Service `catalog-api` are illustrative names; replace them according to your test environment.

## 1. Distinguishing Version Layers

### 1.1. Cluster Version Is Not the Resource apiVersion

`Kubernetes 1.x.y` is the cluster release version. Meanwhile, `v1`, `apps/v1`, or `discovery.k8s.io/v1` identifies the API version of each resource group.

For example:

| Object | Value to understand |
| --- | --- |
| Kubernetes cluster | A release with a specific major/minor/patch |
| `Service` | Core API group, version `v1` |
| `EndpointSlice` | Group `discovery.k8s.io`, version `v1` |
| `Deployment` | Group `apps`, version `v1` |
| `Role` | Group `rbac.authorization.k8s.io`, version `v1` |

Two resources with the same `v1` version part do not necessarily belong to the same API group. For the core group, the `apiVersion` field simply reads `v1`; the URL typically begins with `/api/v1`. For a named group, the URL begins with `/apis/<group>/<version>`. See [Kubernetes API Overview](https://kubernetes.io/docs/reference/using-api/).

Therefore, changing a client configuration property to `v1` cannot automatically switch every internal call to the right API. You must inspect the actual group, version, resource, and operation.

### 1.2. The Java Client Version Is an Independent Layer

An application also involves these layers:

~~~text
JDK + Spring Boot
        ↓
Spring Cloud release train / BOM
        ↓
Spring Cloud Kubernetes and selected starters
        ↓
Fabric8 client or Kubernetes Java Client
        ↓
HTTP request to a specific API group/version/resource
        ↓
Kubernetes API server and cluster policies
~~~

A successful build proves partial library compatibility within the JVM. It does not prove that the API server still serves the path used by the client.

Conversely, `kubectl get services` succeeding does not prove that the Java client can read EndpointSlices, deserialize the response, and sustain a watch.

### 1.3. Do Not Apply kubectl Version Skew Rules to All Java Clients

Kubernetes supports `kubectl` within one minor version before or after `kube-apiserver`, with additional constraints when API servers in an HA cluster are at different versions. This rule applies specifically to `kubectl`, not as a general support matrix for Java libraries. See [Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/#kubectl).

The Kubernetes Java Client has its own [Versioning and Compatibility matrix](https://github.com/kubernetes-client/java/wiki/2.-Versioning-and-Compatibility). That matrix distinguishes overlapping API sets, APIs present on only one side, and unsupported combinations. When upgrading the client major version, you must also check changes in the generated Java API.

Fabric8 publishes its compatibility policy in the [Kubernetes Client documentation](https://github.com/fabric8io/kubernetes-client#compatibility). Read the documentation matching the exact artifact version in use; statements on the current branch do not substitute for evidence on an older artifact.

## 2. Inventorying APIs Based on Actually Enabled Features

First, clearly record whether the implementation is Fabric8, Kubernetes Java Client, or HTTP DiscoveryClient going through DiscoveryServer. If DiscoveryServer or Configuration Watcher is deployed separately, they are Kubernetes clients that must be verified independently.

An initial inventory may look like this:

| Feature | API/resource to cross-check | Operations typically checked | Scope conditions |
| --- | --- | --- | --- |
| Reading ConfigMaps via API | Core `v1` / `configmaps` | `get`; possibly `list` depending on source selection | Source name, labels, namespace |
| Reading Secrets via API | Core `v1` / `secrets` | `get`; possibly `list` depending on source selection | Only when the API reading mechanism is enabled |
| Discovery using Endpoints | Core `v1` / `services`, `endpoints` | `get`/`list`/`watch` depending on implementation | Check effective configuration |
| Discovery using EndpointSlices | `discovery.k8s.io/v1` / `endpointslices` and Service | `get`/`list`/`watch` depending on implementation | Supported by both cluster and client |
| Pod metadata or health | Core `v1` / `pods` | `get`/`list`/`watch` per feature | Do not assume every application needs it |
| Configuration Watcher | ConfigMap/Secret and resources used to locate target apps | `list`/`watch` and reading related resources | Separate identity of the watcher |
| Leader election if enabled | ConfigMap or Lease per implementation | Read/update, possibly create or watch | Do not infer from another starter's name |
| Deploying workloads/RBAC | `apps/v1`, `rbac.authorization.k8s.io/v1`... | Operations of the deployment tool | Separate from the application's runtime permissions |

This table is a starting point for cross-checking requests, not a shared RBAC manifest. Record the namespace scope and selectors next to each row.

Cases that must be separated:

- **Mounting ConfigMap/Secret as a volume:** the application may only read files; in that case, the API requests to sync the volume belong to Kubernetes components, not automatically to the Java process.
- **Reading ConfigMap/Secret via the Spring Cloud Kubernetes client:** the Pod's own identity needs the corresponding API read permissions.
- **Configuration Watcher:** receiving Kubernetes events and sending a refresh request to the application are two distinct hops.
- **LoadBalancer:** the call path depends on the mode. The 3.3 branch documentation describes `POD` mode relying on DiscoveryClient and `SERVICE` mode relying on Service. See [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html).

If the application uses HTTP DiscoveryClient, a Kubernetes API error may occur inside DiscoveryServer while the application's logs only show an HTTP error talking to that server.

## 3. Capturing Runtime Configuration Before Assessing Compatibility

Create a verification profile instead of noting generically "uses Spring Cloud Kubernetes":

| Information | Details to record |
| --- | --- |
| Deployment artifact | Actual image tag and digest |
| JVM platform | JDK, Spring Boot, Spring Cloud BOM |
| Kubernetes integration | Spring Cloud Kubernetes version and starters |
| Client | Fabric8 or Kubernetes Java Client, resolved version |
| API server | Version and cluster distribution/provider |
| Features | Discovery, config sources, watcher, load-balancer mode |
| Identity | Namespace and ServiceAccount of each component |
| API groups | Group/version/resource/verb in use |
| Test milestone | Current cluster, target cluster, timestamp |

In the Maven project under inspection, you can view the dependency tree:

~~~powershell
mvn dependency:tree "-Dincludes=org.springframework.cloud:*,io.fabric8:*,io.kubernetes:*"
~~~

This command is executed inside the application project being evaluated. The output to read is the **finally resolved** versions, including transitive dependencies. Cross-check against the packaged artifact or SBOM of the exact image; a POM on another branch is not runtime evidence.

Do not manually override a new Java client into an old application just because that client includes models for a newer Kubernetes version. Spring Cloud Kubernetes may be calling methods or using data types compatible only with the client managed by the current dependency set.

When running multiple replicas, verify the image and effective configuration across each version group. An incomplete rollout may cause only part of the traffic to use the old API.

## 4. Checking What the API Server Actually Serves

### 4.1. Explicitly Select the Context and Read Versions

The following commands use the specified context without changing `kubectl`'s current context:

~~~powershell
$contextName = "CONTEXT_NAME_TO_CHECK"
$ns = "compat-lab"
$serviceName = "catalog-api"

kubectl --context=$contextName version -o json
kubectl --context=$contextName get --raw /version
~~~

Read `clientVersion` and `serverVersion` separately. In an HA cluster undergoing an upgrade, a single response through a load balancer does not describe every API server; obtain rollout details from cluster operations.

If `kubectl` cannot connect or is not permitted to read discovery, keep the conclusion as **unverified**, rather than stating that the cluster does not support the resource.

### 4.2. List Group/Versions and Resources

~~~powershell
kubectl --context=$contextName api-versions
kubectl --context=$contextName api-resources --cached=false -o wide
kubectl --context=$contextName api-resources --api-group=discovery.k8s.io --cached=false -o wide
~~~

In the output, inspect `APIVERSION`, `NAME`, `KIND`, `NAMESPACED`, and `VERBS`. `VERBS` here are the operations supported by the resource according to discovery, not the ServiceAccount's permissions.

`--cached=false` avoids intentionally using a cached resource list. Discovery errors must be resolved before drawing conclusions from the rest of the output. See [kubectl api-resources reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_api-resources/).

The preferred API list does not necessarily show every served version of the same resource. When you need to verify a specific version, query the exact discovery path.

### 4.3. Check the Exact Group/Version

~~~powershell
$rawDiscovery = kubectl --context=$contextName get --raw /apis/discovery.k8s.io/v1 --request-timeout=10s
if ($LASTEXITCODE -ne 0) {
    throw "Could not verify discovery.k8s.io/v1"
}

$discovery = $rawDiscovery | ConvertFrom-Json
$discovery.resources |
    Where-Object { $_.name -eq "endpointslices" } |
    Select-Object name, kind, namespaced, verbs
~~~

The `endpointslices` resource must appear in the returned document if that is the API the application needs. For core APIs, do the same on `/api/v1` and search for `services`, `configmaps`, or relevant resources.

If a group has multiple versions, you can read:

~~~powershell
kubectl --context=$contextName get --raw /apis/discovery.k8s.io
~~~

Distinguish `versions` from `preferredVersion`. An older client may call a version different from the preferred version chosen by `kubectl`. The discovery API exposes the surface published by the API server; see [Kubernetes Discovery API](https://kubernetes.io/docs/concepts/overview/kubernetes-api/#discovery-api).

Do not change `apiVersion` in the application's Deployment manifest to fix HTTP paths generated by the Java client. Those two places belong to two different API call flows.

## 5. Key Example: Endpoints and EndpointSlice

### 5.1. Distinguishing Deprecated From Removed

Kubernetes deprecated the Endpoints API starting in **1.33**. This does not mean `/api/v1/endpoints` stopped being served in that version. Deprecation warnings should be recorded and a migration plan prepared. See [Endpoints Deprecation Announcement](https://kubernetes.io/blog/2025/04/24/endpoints-deprecation/).

Another example with a sharper outcome: `discovery.k8s.io/v1beta1` for EndpointSlice **is no longer served starting in Kubernetes 1.25**; the `discovery.k8s.io/v1` version has existed since 1.21. Switching APIs also involves representation changes in topology fields, so do not just edit the version string and ignore how the data is read. See [Deprecated API Migration Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/#endpointslice).

| Status | Operational meaning |
| --- | --- |
| API is served with no known issues | Proceed to verify permissions, client, and behavior |
| API is still served but deprecated | Can run; needs a remediation plan and upgrade target check |
| API is no longer served | The client calling that path must be changed |
| API exists but lacks permission | Fix permissions/scope per request; do not conclude the API was removed |
| API is callable but has no backends | Check data, selectors, and readiness |

Kubernetes can return `Warning` headers, audit info, and metrics related to requests against deprecated APIs. Use this data to find workloads still calling old APIs; do not rely solely on searching for `apiVersion` strings in manifests. See [Kubernetes Deprecation Policy](https://kubernetes.io/docs/reference/deprecation-policy/).

### 5.2. Enabling EndpointSlice When Supported by the Spring Cloud Kubernetes Branch

The following example references the **Spring Cloud Kubernetes 3.3** documentation; this is a reference milestone for the property, not a deployment version directive:

~~~yaml
spring:
  cloud:
    kubernetes:
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - compat-lab
        use-endpoint-slices: true
~~~

This documentation branch describes the property `spring.cloud.kubernetes.discovery.use-endpoint-slices`; the cluster must also support the corresponding API and have RBAC for EndpointSlice. For other versions, cross-check the documentation and effective configuration before applying. See [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

Do not infer that the property took effect simply because the application accepted the YAML file. You need to observe the request or logs of the running implementation, and then verify the backends returned by `DiscoveryClient`.

### 5.3. Granting Permissions on the Right API Group

The Role/RoleBinding example below is for an existing lab namespace, with ServiceAccount `catalog-client` already created and attached to the Pod:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-client-discovery
  namespace: compat-lab
rules:
  - apiGroups: [""]
    resources: ["services", "pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-client-discovery
  namespace: compat-lab
subjects:
  - kind: ServiceAccount
    name: catalog-client
    namespace: compat-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-client-discovery
~~~

This is an illustrative permission set for discovery that also reads Pods in the lab. Adjust according to the actual requests made by the implementation; do not treat every rule as a mandatory minimum for every application.

The key detail is `apiGroups: ["discovery.k8s.io"]`, not `apiGroups: ["discovery.k8s.io/v1"]`. RBAC rules specify the group; the version belongs to the API URL. Permission to read `endpoints` in the core group does not automatically include `endpointslices` in a different group. See [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

The permission set above does not grant reading ConfigMaps/Secrets. If the application needs those features, add rules matching the actual sources and scope used. Likewise, do not grant cluster-wide permissions just to avoid specifying a namespace.

## 6. Testing With the Application's Identity

### 6.1. Identify the Exact ServiceAccount

Fetch the actual running Pod and read the identity attached to it:

~~~powershell
$podName = "CATALOG_CLIENT_POD_NAME"
kubectl --context=$contextName get pod $podName -n $ns -o jsonpath='{.spec.serviceAccountName}'
~~~

If the application, DiscoveryServer, and Configuration Watcher use three different ServiceAccounts, verify all three according to their respective tasks.

### 6.2. Check Permissions Separately From API Existence

~~~powershell
$saName = "catalog-client"
$saSubject = "system:serviceaccount:$($ns):$saName"

kubectl --context=$contextName auth can-i list services -n $ns --as=$saSubject
kubectl --context=$contextName auth can-i get endpointslices.discovery.k8s.io -n $ns --as=$saSubject
kubectl --context=$contextName auth can-i list endpointslices.discovery.k8s.io -n $ns --as=$saSubject
kubectl --context=$contextName auth can-i watch endpointslices.discovery.k8s.io -n $ns --as=$saSubject
~~~

The operator needs impersonation permissions to use `--as`. If impersonation is denied, that is not a permission test result for the ServiceAccount. For permissions assigned via groups, impersonate the relevant groups as well or test using the real identity inside a Pod.

`auth can-i` answers the authorization question; it does not replace making a request to read resources, deserializing the response, or maintaining a watch. See [kubectl auth can-i reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

### 6.3. Call the Exact Collection URL

Example of reading EndpointSlices for Service `catalog-api` using the exact API version:

~~~powershell
$selector = [uri]::EscapeDataString("kubernetes.io/service-name=$serviceName")
$collectionPath = "/apis/discovery.k8s.io/v1/namespaces/$ns/endpointslices"
$listUrl = "$($collectionPath)?labelSelector=$selector"

$rawList = kubectl --context=$contextName --as=$saSubject get --raw $listUrl --request-timeout=10s
if ($LASTEXITCODE -ne 0) {
    throw "EndpointSlice list request did not succeed"
}

$sliceList = $rawList | ConvertFrom-Json
[pscustomobject]@{
    ApiVersion = $sliceList.apiVersion
    Kind = $sliceList.kind
    SliceCount = @($sliceList.items).Count
}
~~~

A successful response with `items: []` proves the request was processed, but does not yet prove that discovery returns the required backends.

If the list is empty, check:

- Does the namespace match the target Service?
- Does the `kubernetes.io/service-name` label match?
- Does the Service have a selector and backends as designed?
- Are the backend Pods Ready?
- Does the workload use a selectorless Service or resources managed by another controller?

A Service can have multiple EndpointSlices. Do not read only the first Slice and assume it represents the complete set of instances. See [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

### 6.4. Test Watch With the Exact Version

~~~powershell
$watchUrl = "$($collectionPath)?watch=true&timeoutSeconds=20&labelSelector=$selector"

kubectl --context=$contextName --as=$saSubject get --raw $watchUrl --request-timeout=25s
~~~

Open another terminal and make a controlled change to the lab backend, such as adding a replica that is allowed to run. Record the events and compare them against the changes observed by the application.

This raw watch snippet tests the endpoint and event stream; it does not implement the full list-then-watch flow, `resourceVersion` management, and reconnect logic of the Java client. A watch ending after `timeoutSeconds` is expected behavior to distinguish from incompatibility errors.

Seeing no events when no changes occurred is not enough to conclude the watch is broken. Nor should a single successful watch opening be taken as proof that the informer will recover after a disruption.

## 7. Testing the Java Client Itself Inside the Pod

`kubectl` impersonation still uses `kubectl`'s network path, TLS stack, and credential retrieval mechanism. Therefore, the next step must use the actual application image, client runtime, and ServiceAccount on the target cluster.

### 7.1. Read Test Using the Spring-Managed Fabric8 Client

The following sample is for an application using Fabric8 that already has a `KubernetesClient` bean. It runs only when the `k8s-api-smoke` profile is active and only reads Services/EndpointSlices:

~~~java
package example.compatibility;

import io.fabric8.kubernetes.client.KubernetesClient;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("k8s-api-smoke")
public class KubernetesApiSmokeConfiguration {

    private static final Logger log =
            LoggerFactory.getLogger(KubernetesApiSmokeConfiguration.class);

    @Bean
    ApplicationRunner verifyKubernetesApi(KubernetesClient client) {
        return args -> {
            String namespace = client.getNamespace();
            if (namespace == null || namespace.isBlank()) {
                throw new IllegalStateException("Missing client namespace");
            }

            var services = client.services()
                    .inNamespace(namespace)
                    .list();

            var slices = client.discovery().v1().endpointSlices()
                    .inNamespace(namespace)
                    .withLabel("kubernetes.io/service-name", "catalog-api")
                    .list();

            boolean servicePresent = services.getItems().stream()
                    .anyMatch(service ->
                            "catalog-api".equals(service.getMetadata().getName()));

            if (!servicePresent || slices.getItems().isEmpty()) {
                throw new IllegalStateException(
                        "Lab fixture catalog-api or its EndpointSlices is missing");
            }

            log.info("k8s_api_smoke_pass namespace={} services={} slices={}",
                    namespace,
                    services.getItems().size(),
                    slices.getItems().size());
        };
    }
}
~~~

Prepare the `catalog-api` Service and lab backend before running. The sample intentionally treats missing fixtures as a failure to avoid recording a PASS from an empty collection.

The sample reuses the existing client bean rather than creating a new client that could pick up a different kubeconfig or credentials. DSL method names must be checked against the resolved Fabric8 version. For Kubernetes Java Client, write an equivalent test using that client's API; do not add Fabric8 just to run the example.

Add the test profile to the lab's active profile set while keeping required business profiles. Because an error in `ApplicationRunner` can cause the test startup to fail, enable this profile only for prepared verification runs.

This test confirms connectivity, read permissions, and the ability to deserialize the called models. It does not yet verify:

- Watch/informer behavior and recovery after disconnection.
- How Spring Cloud `DiscoveryClient` filters or converts EndpointSlices into instances.
- Port selection and handling of backend status.
- Spring Cloud LoadBalancer actually calling the target service.
- ConfigMap/Secret loading into the `Environment` or being refreshed.

### 7.2. Testing Spring Feature Behavior

Use a test application or an internal diagnostic endpoint to call `DiscoveryClient.getInstances("catalog-api")` and observe the eligible instances. Do not expose diagnostic endpoints publicly.

Perform two observation passes:

1. **Initial state:** instances have matching host/port, and calls to the backend succeed.
2. **After backend changes:** add/remove a replica or make a backend unready in the lab, then measure how long it takes for the instance set to update.

If the application uses LoadBalancer `POD` mode, test the branch based on `DiscoveryClient`. If it uses `SERVICE` mode, verify the corresponding Service/port selection and call path. Simply testing DNS or curling the Service is insufficient to cover both modes.

Observe both cold startup and steady-state Pod execution. A client that only fails during informer creation or initial cache sync may not surface through business requests served from stale cache.

## 8. Testing ConfigMap, Secret, and Configuration Watcher

### 8.1. Separating Config-Reading API From Effective Configuration

For ConfigMaps read via the API, verify both the source read request and the properties that entered the application. The API returning the ConfigMap does not prove Spring picked the right source name, profile, or precedence order.

Spring Cloud Kubernetes allows selecting ConfigMaps by configured name and namespace; see [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

In the lab, use a non-sensitive property, for example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-client-config
  namespace: compat-lab
data:
  demo.message: before-upgrade
~~~

If the application is configured to read this exact source, verify that the effective value is `before-upgrade` through a prepared internal inspection mechanism.

For Secrets, test using a dedicated lab Secret and record only whether reading/loading succeeded. Do not print tokens, passwords, or entire Secret responses as evidence.

### 8.2. Testing the Watcher as an Independent Workload

With Configuration Watcher, verify step by step:

| Stage | Evidence needed |
| --- | --- |
| Initial source read/list | Watcher can access ConfigMaps/Secrets in the configured namespace |
| Receiving change events | Logs/events correspond to the lab source update |
| Selecting valid sources | Labels and filter conditions match watcher configuration |
| Identifying target applications | Namespace, Service, and metadata match design |
| Sending refresh or Bus event | Delivery channel succeeds |
| Application applies the change | Effective value or related beans update as expected |

The watcher documentation describes source label requirements and the refresh request mechanism; merely editing ConfigMap content is not enough for every application to auto-update. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

In the lab, change `demo.message` to `after-upgrade` using your active update workflow. Measure from the moment the resource changes until the application sees the new value. If the watch API still works but the refresh request returns HTTP 403, check the target application's security settings; that is not evidence that the Kubernetes API changed versions.

If the application only reads mounted files at startup with no refresh mechanism, the result "file changed but bean did not" must be evaluated against that design.

## 9. Reading Errors by Layer

| Symptom | Cause category to check | Next evidence |
| --- | --- | --- |
| `404` on a group/version collection | API version not served or wrong URL | Discovery for exact group/version and URL called by client |
| `404` when reading a single object | Wrong name/namespace or object missing | List collection using the same identity |
| `403 Forbidden` | RBAC, scope, or identity | Resource/verb/namespace/user in the error |
| `401 Unauthorized` | Invalid credentials or not sent properly | Pod/client authentication mechanism |
| `410 Gone` on watch | `resourceVersion` too old for server history | Informer relist/reconnect capability |
| `400/422` | Query, schema, field, or invalid value | Status response and schema for that exact version |
| JSON/model deserialization error | Client cannot handle response or model dependency mismatch | Sanitized body and runtime versions |
| `NoSuchMethodError` / `ClassNotFoundException` | Library conflict in the JVM | Dependency tree and packaged artifact |
| CA, TLS, DNS, or timeout error | Connection path, trust store, proxy, or load | Network path and client configuration |
| List succeeds but no instances found | Data, selector, readiness, port, or instance mapping | API response and `DiscoveryClient` result |

HTTP 410 on watch does not have the same meaning as a removed API. Kubernetes allows the server not to retain infinite `resourceVersion` history; the client must handle resynchronization appropriately. See [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/#efficient-detection-of-changes).

When collecting HTTP traces, record only the method, path, status, timing, and required fields. Avoid enabling global request/response body logging for Secrets or `Authorization` headers.

You can use the following decision tree:

~~~mermaid
flowchart TD
    A[Feature does not work on target cluster] --> B{Is the right group/version/resource served?}
    B -->|Not verified| C[Inspect discovery and actual request]
    B -->|No| D[Choose compatible API/client/implementation]
    B -->|Yes| E{Does runtime identity have permission and connectivity?}
    E -->|No| F[Fix credentials, RBAC, or network path]
    E -->|Yes| G{Can the Java client deserialize and watch changes?}
    G -->|No| H[Check dependencies and client behavior]
    G -->|Yes| I[Check Spring configuration and business behavior]
~~~

Do not treat a generic log line like "failed to load cache" as a final conclusion. Find the root error and the request that caused it before changing versions.

## 10. Checking Manifests and Preparing Upgrades

### 10.1. Server-Side Dry-Run Has Its Own Scope

Deployment manifests can also use old APIs. Example of checking a lab Service against the target API server without saving the resource:

~~~powershell
@'
apiVersion: v1
kind: Service
metadata:
  name: catalog-api-compat-check
  namespace: compat-lab
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
'@ | kubectl --context=$contextName apply --dry-run=server -f -
~~~

The namespace must exist and the deploying account needs appropriate permissions. Server-side dry-run helps validate requests, schema validation, and admission for manifests; see [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/#dry-run).

A Service dry-run cannot test the Java client listing/watching EndpointSlices. Similarly, a manifest passing schema checks does not prove backends are Ready or that refresh works.

For real manifests, check the rendered output from Helm/Kustomize, RBAC, and auxiliary controllers as well. Searching only application source code for old APIs can miss deployment artifacts.

### 10.2. Use a Two-Way Matrix When Changing Both Application and Cluster

Let `A0` be the current image, `A1` the planned image, `K0` the current cluster, and `K1` the target cluster:

| Combination | Test purpose |
| --- | --- |
| `A0 × K0` | Establish a baseline of current behavior |
| `A1 × K0` | Verify the new image runs before changing the cluster |
| `A1 × K1` | Verify the target state |
| `A0 × K1` | Verify ability to roll back to the old image if the plan depends on it |

Do not mark an untested cell as PASS. If `A0 × K1` is incompatible because the old image uses a removed API, the rollback plan must have a different verified option. `kubectl rollout undo` only reverts the workload revision; it does not restore the API server or discontinued APIs.

A controllable sequence is often preparing an image supporting APIs common to both clusters, verifying on `K0`, and then verifying on staging `K1`. The final choice also depends on provider constraints and cluster upgrade policies.

### 10.3. Testing Behavior After Disruptions

Beyond initial startup, test in the lab:

- Restarting the application Pod with the same ServiceAccount.
- Adding/removing backends and observing discovery updates.
- Performing a controlled client connection disruption and observing informer recovery.
- Updating the selected config source and measuring refresh effectiveness.
- Observing across credential rotation and necessary reconnect cycles.
- Checking readiness alongside business outcomes, not just HTTP liveness.

A passing liveness probe only indicates the current probe condition is met. Do not bundle all compatibility checks into liveness, as dependency or external API failures can trigger restart loops instead of providing useful evidence.

## 11. Result Record and Decision Criteria

Use a results table tied to the **exact image, cluster, identity, and configuration**:

| Item | Result | Evidence to keep |
| --- | --- | --- |
| Dependency inventory | PASS/FAIL/NOT TESTED | Resolved client versions and image digest |
| API discovery | PASS/FAIL/NOT TESTED | Group/version/resource on target cluster |
| RBAC/runtime identity | PASS/FAIL/NOT TESTED | ServiceAccount, scope, verbs verified |
| Java client requests | PASS/FAIL/NOT TESTED | URL/status, successful read and deserialization |
| Discovery/LoadBalancer | PASS/FAIL/NOT TESTED | Instances and backend calls before/after changes |
| ConfigMap/Secret | PASS/FAIL/NOT TESTED/N/A | Selected sources and effective properties |
| Configuration Watcher | PASS/FAIL/NOT TESTED/N/A | Event reception through application refresh |
| Reconnect/restart | PASS/FAIL/NOT TESTED | Recovery behavior and latency |
| Deprecated APIs | Yes/No/UNVERIFIED | Remaining workload calls, replacement API, and plan |
| Rollback plan | VERIFIED/UNVERIFIED | Image/cluster combination tested in practice |

Use `N/A` only when the feature is unused and no configuration or dependency accidentally triggers related requests. This helps scope permissions and testing to deployment needs.

You can confirm readiness for the tested scope when:

1. All required APIs are served by the target cluster, or a verified replacement exists.
2. Runtime uses the right client/dependencies and the right ServiceAccount.
3. Required operations succeed, including list/watch or updates if the feature requires them.
4. Corresponding Spring behavior works properly after startup, data changes, and reconnects.
5. Deprecation warnings, remaining limitations, and the upgrade/rollback plan are clearly documented.

A valid conclusion is: "This image, with the recorded configuration and identity, passed EndpointSlice discovery and ConfigMap update tests on the target cluster." Avoid overgeneralizing into a guarantee for all Spring Cloud Kubernetes features or all Kubernetes versions without corresponding evidence.
