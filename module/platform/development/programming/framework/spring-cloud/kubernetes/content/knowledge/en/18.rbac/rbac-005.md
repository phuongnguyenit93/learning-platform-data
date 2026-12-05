# Distinguishing get, list, and watch Permissions

In the **RBAC Authorization** chapter of the **SPRING_CLOUD_KUBERNETES** module, the three verbs `get`, `list`, and `watch` determine how an application or controller reads the Kubernetes API. Understanding them helps you grant the right permissions for DiscoveryClient, ConfigMap/Secret config sources, and Configuration Watcher, as well as explain errors like "starts up fine but does not receive changes."

This lesson uses ConfigMaps as the illustrative object. Authorization concepts apply similarly to other resources, though API groups, namespace scope, subresources, and actual requests must still be determined individually.

## 1. Three Different RBAC Verbs Despite All Using HTTP GET

| RBAC Verb | Request Intent | Typical Result |
| --- | --- | --- |
| `get` | Read a single object by name | One ConfigMap |
| `list` | Read a collection of objects | ConfigMapList with an `items` array |
| `watch` | Monitor an object or collection over time | Stream of change notifications |

Example paths:

```http
GET /api/v1/namespaces/rbac-lab/configmaps/orders-service

GET /api/v1/namespaces/rbac-lab/configmaps

GET /api/v1/namespaces/rbac-lab/configmaps?watch=true
```

The first request requires `get`, the second requires `list`, and the third requires `watch`. You cannot look solely at the HTTP GET method and conclude a Role must have the `get` verb. Kubernetes maps resource requests by both path and operation type; see [Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/).

Verbs are granted independently. A Role with `get` does not automatically have `list/watch`; a Role with `list/watch` is not automatically permitted to issue a single-name `get` request either.

CLI command names can be misleading:

```powershell
kubectl -n rbac-lab get configmap orders-service
kubectl -n rbac-lab get configmaps
kubectl -n rbac-lab get configmaps --watch
```

Even though all three use the word `get`, these commands perform different kinds of reads. `--watch` also performs an initial read step followed by watching. See `--watch`, `--watch-only`, and `--raw` in [kubectl get](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_get/).

## 2. get: Reading a Single Known Object by Name

Suppose the orders application knows the exact configuration source is `rbac-lab/orders-service`:

```http
GET /api/v1/namespaces/rbac-lab/configmaps/orders-service
```

An abbreviated response looks like:

```json
{
  "apiVersion": "v1",
  "kind": "ConfigMap",
  "metadata": {
    "name": "orders-service",
    "namespace": "rbac-lab",
    "resourceVersion": "42010"
  },
  "data": {
    "app.config.revision": "cfg-1"
  }
}
```

This is a single object with no `items` array. The single-name read API path and the ConfigMap collection read path are described in [ConfigMap API](https://kubernetes.io/docs/reference/kubernetes-api/core/config-map-v1/).

A rule snippet allowing reads for this exact name is:

```yaml
- apiGroups: [""]
  resources: ["configmaps"]
  resourceNames: ["orders-service"]
  verbs: ["get"]
```

The `get` permission fits when the application knows the name and the client actually invokes the single-name read path. It does not automatically allow:

- Listing other ConfigMaps.
- Opening a change-notification stream.
- Updating the ConfigMap just read.
- Reading the same name in another namespace.

Do not equate "name is known in Spring configuration" with "the library definitely calls get." An implementation might read the whole collection and pick the object in memory. The Spring Cloud Kubernetes mapping section below clarifies this difference.

## 3. list: Reading a Collection, Not Just Names

A list request has no object name at the end of the path:

```http
GET /api/v1/namespaces/rbac-lab/configmaps
```

Abbreviated example response:

```json
{
  "apiVersion": "v1",
  "kind": "ConfigMapList",
  "metadata": {
    "resourceVersion": "42020"
  },
  "items": [
    {
      "metadata": {
        "name": "orders-service",
        "namespace": "rbac-lab",
        "resourceVersion": "42010"
      },
      "data": {
        "app.config.revision": "cfg-1"
      }
    },
    {
      "metadata": {
        "name": "inventory-service",
        "namespace": "rbac-lab",
        "resourceVersion": "42012"
      },
      "data": {
        "app.config.revision": "inv-1"
      }
    }
  ]
}
```

The key observation is that the response contains the full data of each ConfigMap. That `kubectl` defaults to printing a table with fewer columns is a display choice, not a data restriction of the `list` permission.

### Snapshots, Pagination, and resourceVersion

A list result represents a snapshot of the queried resource set. When paginating, the client must handle `metadata.continue` to fetch subsequent chunks; retrieving the first page does not prove you have the entire collection.

The list's `metadata.resourceVersion` is the checkpoint for the returned collection. When building a cache for the whole collection, use the list's checkpoint to chain into a watch, rather than picking the `resourceVersion` of an individual item. Metadata structure and continuation tokens are described in [ListMeta](https://kubernetes.io/docs/reference/kubernetes-api/definitions/list-meta-v1-meta/).

The `resourceVersion` numbers in this lesson are illustrative values only. Clients must treat them as opaque strings and pass them back per the protocol—never increment them by one, convert them to timestamps, or use them as business version numbers. See [ObjectMeta](https://kubernetes.io/docs/reference/kubernetes-api/definitions/object-meta-v1-meta/).

### Listing a Single Element Is Still list

The following request can return one element or zero elements:

```http
GET /api/v1/namespaces/rbac-lab/configmaps?fieldSelector=metadata.name%3Dorders-service
```

It is still a `list` request because it queries a collection using a filter. The number of elements in the response does not change the verb into `get`.

The `metadata.name` field selector is supported by Kubernetes to select objects by name; see [Field Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/field-selectors/).

## 4. watch: Following a Stream of Changes

A watch request can resume from a previously read checkpoint:

```http
GET /api/v1/namespaces/rbac-lab/configmaps?watch=true&resourceVersion=42020&timeoutSeconds=45
```

Instead of a static ConfigMapList, the client reads a sequence of events. Abbreviated example:

```json
{
  "type": "MODIFIED",
  "object": {
    "apiVersion": "v1",
    "kind": "ConfigMap",
    "metadata": {
      "name": "orders-service",
      "namespace": "rbac-lab",
      "resourceVersion": "42031"
    },
    "data": {
      "app.config.revision": "cfg-2"
    }
  }
}
```

Common notification types:

| Type | How to Interpret When Processing |
| --- | --- |
| `ADDED` | Object appeared in the watched set; can also be an initial synthetic event depending on mode |
| `MODIFIED` | Receives the new state of a changed object |
| `DELETED` | Receives notice that an object was removed from the watched set |
| `ERROR` | Stream error event that the client must handle |
| `BOOKMARK` | `resourceVersion` progress checkpoint, not a new business configuration |

The payload of `ADDED/MODIFIED` contains the object state, not merely a pair of "object name + modified field name." The `type/object` structure is described in [WatchEvent](https://kubernetes.io/docs/reference/kubernetes-api/definitions/watch-event-v1-meta/).

Bookmarks are a watch protocol capability; clients should not assume the server sends them on a fixed interval. Parameters `allowWatchBookmarks` and `timeoutSeconds` are described in [ConfigMap API](https://kubernetes.io/docs/reference/kubernetes-api/core/config-map-v1/).

A silent stream does not necessarily mean an error: there may simply be no matching changes yet. Conversely, opening a connection does not prove the application has processed payloads or updated beans.

## 5. Why Do Informers Usually Need Both list and watch?

A cache needs to know the current state before applying subsequent updates. The traditional flow is:

```mermaid
sequenceDiagram
    participant C as Client / informer
    participant K as Kubernetes API
    participant M as Local Cache
    C->>K: LIST ConfigMaps in selected scope
    K-->>C: items + list resourceVersion
    C->>M: Build initial state
    C->>K: WATCH from received resourceVersion
    K-->>C: ADDED / MODIFIED / DELETED
    C->>M: Update state
    Note over C,K: Connection may expire or need reopening
```

This pattern is clearly shown in [client-go Reflector](https://github.com/kubernetes/client-go/blob/v0.34.0/tools/cache/reflector.go). That is an example of the cache/informer protocol, not a claim that Spring applications use the Go client.

If you only grant `watch` to a client that still performs an initial `list`, the client can fail before ever opening the stream. If you only grant `list`, the cache can initialize yet will not receive continuous updates via watch.

### Recovering After Disconnection

A watch is not an infinitely persistent connection. When reopening, the client must retain or reset an appropriate checkpoint. If the server no longer holds the history requested by the client, it may return `410 Gone`; the client must re-sync state before continuing.

[Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/) describes handling expired watch history by clearing/refreshing the cache, re-reading state, and starting a watch from the new `resourceVersion`.

In business design, events should be treated as signals to reconcile desired state. Do not rely on receiving a watch event once as a guarantee that a side-effecting action happens exactly once.

### Does Every watch Always Require list?

No. `watch` is a separate verb; `list` is required when the client path actually performs a list. Kubernetes/client versions supporting streaming initial state can use watch with `sendInitialEvents` to initialize state via synthetic events.

This mechanism was introduced in [Enhancing Kubernetes API Server Efficiency with API Streaming](https://kubernetes.io/blog/2024/12/17/kube-apiserver-api-streaming/). Availability and fallback depend on client/server versions. Do not drop `list` from a library's manifest solely because the cluster supports streaming: confirm which path the library itself actually uses.

## 6. Direct Mapping to Spring Cloud Kubernetes

### 6.1. Loading ConfigMaps: Source Name Alone Does Not Determine the Verb

Use **Spring Cloud Kubernetes 5.1.0, Kubernetes Java Client** as the baseline for configuration examples. Application dependencies should be managed by a compatible BOM/release train.

In the named-source reading path:

| Mode | Query Behavior in Reference Implementation | Permission Need to Evaluate |
| --- | --- | --- |
| `SINGLE` | Reads each name one by one | `get` for the names being read |
| `BATCH` | Reads the ConfigMap collection in the namespace and filters sources | `list` within the query scope |

You can compare the single-name read call in [KubernetesClientSourcesSingleRead](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-client-config/src/main/java/org/springframework/cloud/kubernetes/client/config/KubernetesClientSourcesSingleRead.java) and the collection read call in [KubernetesClientSourcesBatchRead](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.1.0/spring-cloud-kubernetes-client-config/src/main/java/org/springframework/cloud/kubernetes/client/config/KubernetesClientSourcesBatchRead.java).

Configuration snippet illustrating source selection:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        namespace: rbac-lab
        name: orders-service
        read-type: SINGLE
        include-profile-specific-sources: false
      secrets:
        enabled: false
```

This snippet illustrates the configuration loading path, not all other features of a complete application. If discovery, health contributors, or custom logic also call the API, their requests must be accounted for as well.

`SINGLE/BATCH` selection and profile-specific source loading are described in [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html). Do not apply a new property to an older image without verifying version support.

### 6.2. Configuration Watcher and Receiving Application

The watcher must maintain observation of config sources; the receiving application needs the ability to re-read its selected sources. The two processes can use two different ServiceAccounts and two different sets of verbs:

```text
Configuration Watcher
    -> list/watch ConfigMaps via informer path
    -> emit HTTP or Bus notification

Orders application
    -> receive notification
    -> re-read ConfigMap via get if using SINGLE named source
       or re-read file if configuration is mounted
    -> apply appropriate refresh mechanism
```

Being able to read a ConfigMap in the application does not prove the watcher has `watch` permission. The watcher receiving changes does not prove the application has permission to re-read API sources either. See the controller's role in [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Kubernetes watch permissions alone do not guarantee refresh succeeds. You must still verify notification delivery, data sources, and Spring state update mechanisms.

### 6.3. DiscoveryClient and LoadBalancer

Calling Java `DiscoveryClient.getInstances("inventory-service")` does not mean the Kubernetes request always carries the `get` verb. Results may come from a cache maintained by `list/watch` or from another query path depending on the implementation.

Namespace scope and DiscoveryClient types are described in [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html). When EndpointSlice is enabled, the watched resource belongs to the `discovery.k8s.io` API group; changing API group does not merge the three verbs into one shared permission.

LoadBalancer `POD` mode relies on DiscoveryClient; `SERVICE` mode still performs a Service lookup step. Therefore, analyze the requests of the deployment path rather than inferring permissions from Java method names or load balancing modes. See [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

## 7. Independent Read Verbs Do Not Mean Data Is Hidden

Consider a ServiceAccount that only has:

```yaml
- apiGroups: [""]
  resources: ["configmaps"]
  verbs: ["list", "watch"]
```

This identity will be denied when calling `get` directly on a single ConfigMap, yet can still read that ConfigMap via `list` or `watch` responses within its granted scope. Lacking the `get` verb does not block the other two read paths.

Kubernetes notes that `get`, `list`, and `watch` can all return full resource details. For Secrets, `list` can expose the data portion of the returned Secrets; see [Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/).

Base64 in Secret data fields does not constitute a security boundary for a subject already able to read the response. Do not grant `list/watch` on Secrets merely to "see names" or "know something changed"; refer to [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Two separate questions must be checked:

1. Is the specific request authorized?
2. Does the identity have another read path to retrieve the same data?

A `no` answer for one request is not enough to conclude what total data an identity can view.

## 8. Lab: Two Identities with Two Read Permission Sets

The lab below uses only ConfigMaps containing illustrative data. Assume the `rbac-lab` namespace already exists and the lab deployer has permission to create the described objects.

Create two identities:

- `config-reader`: only `get` ConfigMap `orders-service`.
- `config-observer`: `list/watch` ConfigMaps in the namespace, without direct `get`.

### 8.1. Manifests

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-service
  namespace: rbac-lab
data:
  app.config.revision: "cfg-1"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: inventory-service
  namespace: rbac-lab
data:
  app.config.revision: "inv-1"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: rbac-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-observer
  namespace: rbac-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-get-one
  namespace: rbac-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-service"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-get-one
  namespace: rbac-lab
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: rbac-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-get-one
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-list-watch
  namespace: rbac-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-list-watch
  namespace: rbac-lab
subjects:
  - kind: ServiceAccount
    name: config-observer
    namespace: rbac-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-list-watch
```

Roles describe rules for resources in a namespace; RoleBindings attach rule sets to ServiceAccounts. The structure of both object kinds is described in [Role API](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-v1/) and [RoleBinding API](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-binding-v1/).

If saved as `rbac-verbs-lab.yaml` in the lab environment, the deployer can apply it with:

```powershell
kubectl apply -f .\rbac-verbs-lab.yaml
```

Read-only ServiceAccounts do not need permissions to create Roles or RoleBindings to perform their function.

### 8.2. Verify Independent Permissions

The commands use impersonation; the runner must have permission to use `--as` with the corresponding identities. That is the tester's permission, not a permission to add to the application.

```powershell
$readerIdentity = "system:serviceaccount:rbac-lab:config-reader"
$observerIdentity = "system:serviceaccount:rbac-lab:config-observer"

kubectl auth can-i get configmaps/orders-service --as=$readerIdentity -n rbac-lab
kubectl auth can-i get configmaps/inventory-service --as=$readerIdentity -n rbac-lab
kubectl auth can-i list configmaps --as=$readerIdentity -n rbac-lab
kubectl auth can-i watch configmaps --as=$readerIdentity -n rbac-lab

kubectl auth can-i get configmaps/orders-service --as=$observerIdentity -n rbac-lab
kubectl auth can-i list configmaps --as=$observerIdentity -n rbac-lab
kubectl auth can-i watch configmaps --as=$observerIdentity -n rbac-lab

kubectl auth can-i list secrets --as=$observerIdentity -n rbac-lab
kubectl auth can-i patch configmaps/orders-service --as=$observerIdentity -n rbac-lab
```

Expected results if no extra bindings grant permissions:

| Request | config-reader | config-observer |
| --- | --- | --- |
| Get ConfigMap `orders-service` | yes | no |
| Get ConfigMap `inventory-service` | no | no |
| List ConfigMaps in `rbac-lab` | no | yes |
| Watch ConfigMaps in `rbac-lab` | no | yes |
| List Secrets | no | no |
| Patch ConfigMap | no | no |

Syntax for checking named resources and impersonation is described in [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

This table demonstrates the independence of verbs. It does not claim the observer cannot see orders data: the observer has `list` and can retrieve that data.

## 9. Observe Real Requests and the Watch Stream

### 9.1. Single-Name Read and Collection Read

Keep the identity variables from the lab. Use `--raw` to request exact URIs:

```powershell
kubectl --as=$readerIdentity get --raw "/api/v1/namespaces/rbac-lab/configmaps/orders-service"

kubectl --as=$readerIdentity get --raw "/api/v1/namespaces/rbac-lab/configmaps"

kubectl --as=$observerIdentity get --raw "/api/v1/namespaces/rbac-lab/configmaps/orders-service"

kubectl --as=$observerIdentity get --raw "/api/v1/namespaces/rbac-lab/configmaps"
```

Expected outcomes respectively: receives the orders ConfigMap, denied list, denied direct get, receives the list containing both ConfigMaps.

Do not use default admin credentials and conclude the application will be permitted. The identity checked by the API server must match the workload's identity; how Kubernetes manages ServiceAccount identities is described in [Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/).

### 9.2. List Then Watch from the List Checkpoint

In the first terminal:

```powershell
$snapshot = kubectl --as=$observerIdentity get --raw "/api/v1/namespaces/rbac-lab/configmaps" | ConvertFrom-Json

$snapshot.items | Select-Object -ExpandProperty metadata | Select-Object name, resourceVersion

$watchResourceVersion = [uri]::EscapeDataString([string]$snapshot.metadata.resourceVersion)
$watchUri = "/api/v1/namespaces/rbac-lab/configmaps?watch=true&resourceVersion=$watchResourceVersion&timeoutSeconds=45"

kubectl --as=$observerIdentity get --raw $watchUri
```

Wait for the stream to open, then use a second terminal with the lab management identity to change `app.config.revision` from `cfg-1` to `cfg-2`:

```powershell
kubectl -n rbac-lab edit configmap orders-service
```

Save the change in the editor. The watch terminal is expected to receive a `MODIFIED` notification with the new data. If 45 seconds elapse, reopen the stream from a fresh snapshot to continue observing.

The edit command is run using the lab management identity because neither reader nor observer has write permissions. Do not grant `patch/update` to either read-only identity just to create test data.

### 9.3. Interpret Results Within the Right Scope

The `MODIFIED` notification proves the client observed a matching Kubernetes change. This lab does not yet prove Spring Environment reloaded the source or business beans used the new value.

If you need to test the refresh chain in Spring, you must have a receiving application, source configuration, notification path, and bean update mechanism. Do not extrapolate API-layer results into business-layer results.

## 10. Restricting list/watch Using resourceNames

If you only want the observer to watch the `orders-service` ConfigMap, consider replacing the rule section of Role `config-list-watch` with:

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-service"]
    verbs: ["list", "watch"]
```

This rule does not mean the API server automatically allows a broad list and silently filters the response. When using `resourceNames` for `list/watch`, the client must send a matching `metadata.name` field selector. This condition is stated in [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

After the lab administrator applies the rule change, compare two requests:

```powershell
kubectl --as=$observerIdentity get --raw "/api/v1/namespaces/rbac-lab/configmaps"

kubectl --as=$observerIdentity get --raw "/api/v1/namespaces/rbac-lab/configmaps?fieldSelector=metadata.name%3Dorders-service"
```

The first request is expected to be denied. The second request carries a matching field selector and can be granted the name-restricted list.

To continue watching, keep the same filter:

```powershell
$scopedSnapshot = kubectl --as=$observerIdentity get --raw "/api/v1/namespaces/rbac-lab/configmaps?fieldSelector=metadata.name%3Dorders-service" | ConvertFrom-Json

$scopedResourceVersion = [uri]::EscapeDataString([string]$scopedSnapshot.metadata.resourceVersion)
$scopedWatchUri = "/api/v1/namespaces/rbac-lab/configmaps?watch=true&fieldSelector=metadata.name%3Dorders-service&resourceVersion=$scopedResourceVersion&timeoutSeconds=45"

kubectl --as=$observerIdentity get --raw $scopedWatchUri
```

Do not assume an informer in Spring or another library sends a field selector this way. If a library initializes an informer to watch a collection by labels, a name-restricted rule may fail to satisfy its initial request.

Label selectors pick resources to process; they do not replace RBAC permission boundaries. To restrict data by operations team, evaluate namespaces, identities, and the request patterns supported by the implementation.

## 11. Diagnose by Denied Verb

The following two messages point to two different investigation paths:

```text
cannot list resource "configmaps" in API group ""
in the namespace "rbac-lab"
```

```text
cannot watch resource "configmaps" in API group ""
in the namespace "rbac-lab"
```

The first message usually requires checking collection read steps: batch mode, selector reads, informer initialization, or re-sync. The second message requires checking the step that opens the watch stream.

| Symptom | Useful Check |
| --- | --- |
| Single-name `get` succeeds yet startup still fails with `list` | Is there a batch path or another `list` step? |
| Cache initializes yet never updates | Was `watch` opened and processed? |
| Watch worked earlier, fails after restart | Which verb does the initial state read step use? |
| Role already has `list` yet request is still `Forbidden` | Are identity, API group, resource, namespace, and name condition exact? |
| `get` is denied yet `list` returns data | Two independent verbs; `list` is still a content-reading path |
| Receives `410 Gone` | Check watch checkpoint and re-sync logic; do not fix with write permissions |
| Watch receives no notifications | Were there matching changes after the checkpoint, is the selector right, and is the stream open? |
| Watch has data yet app uses old config | Check refresh step and Spring state update |

With a long-running cache, a succeeding Java call might only be reading memory. When testing authorization, observe startup, watch reconnection, and re-sync after interruptions.

Do not mechanically add all three verbs after every error. Identify the needed request first, then decide whether to keep the feature, change the query path, or grant the exact missing permission.

## 12. Choose the Permission Set from Required Behavior

For an application reading a single ConfigMap by name at startup, the `SINGLE` path may only need `get` on that name. If switching to collection or batch reads, evaluate `list`. If adding observation via a traditional informer, evaluate both `list` and `watch`; add `get` when the execution path also reads individual names directly.

These verbs must accompany the right resource, API group, namespace, and identity. They also do not include permission to modify Deployments, update ConfigMaps, or manage RBAC.

When a workload does not need to call the API itself—for example, reading mounted config and calling services via DNS—do not grant API permissions just to have "a complete `get/list/watch` set." Narrowing permissions and avoiding wildcards follows [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

A clear permission specification should state: which requests use `get`, which requests use `list`, which process holds a `watch`, and the scope of data each read path can return. That is the basis for selecting the Spring Cloud Kubernetes features truly needed for deployment.
