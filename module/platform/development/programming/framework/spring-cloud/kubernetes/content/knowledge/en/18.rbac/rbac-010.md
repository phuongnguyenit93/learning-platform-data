# Separating Permissions for the Application, Discovery Server, and Configuration Watcher

In the **RBAC Authorization** chapter of the **SPRING_CLOUD_KUBERNETES** module, a system may have three processes all involved in discovery and configuration that nonetheless need very different permissions:

- The business application consumes configuration and calls services.
- Discovery Server reads service information from Kubernetes and exposes it over HTTP.
- Configuration Watcher watches configuration sources and sends refresh notifications.

If all three share one ServiceAccount and one Role reading every resource, opening permissions for the watcher also opens them for the application. When you need to revoke a capability or investigate a failure, responsibility boundaries become hard to trace.

This lesson designs three dedicated identities, builds a permission matrix, and demonstrates an RBAC lab inside one namespace. The goal is to grant permissions only to the **process making the requests**, while verifying the permissions each process must not have.

After this lesson, you will be able to:

- Diagram Kubernetes API call paths and HTTP call paths between components.
- Select separate ServiceAccounts, Roles, and RoleBindings by responsibility.
- Keep the application free of Kubernetes credentials when using HTTP discovery and file-based configuration.
- Separate configuration-watching permissions from configuration-publishing permissions.
- Independently test permissions of the application, Discovery Server, and watcher.

## 1. Identify Who Actually Calls the Kubernetes API

### 1.1. Architecture Chosen in This Lesson

This lesson picks a concrete architecture to avoid granting permissions by assumption:

1. `orders-api` reads configuration from a ConfigMap mounted as a file.
2. The application uses HTTP DiscoveryClient to query `orders-discovery-server`.
3. Discovery Server calls the Kubernetes API to build discovery data.
4. `orders-config-watcher` uses its own direct discovery to locate instances and send HTTP refreshes.
5. The watcher watches only ConfigMaps; Secrets, HA, and leader election are not enabled yet.

HTTP DiscoveryClient is the option meant for Discovery Server. When using this approach, the application does not read the Kubernetes API itself just to fetch instance lists. Discovery Server is the side needing permission to read Pods, Services, and Endpoints for the illustrated discovery mechanism. [Spring Cloud Kubernetes: Discovery Server](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html).

Call paths:

```mermaid
flowchart LR
    APP["orders-api"] -->|HTTP fetch instances| DS["Discovery Server"]
    DS -->|Kubernetes API: discovery| API["Kubernetes API server"]

    WATCH["Configuration Watcher"] -->|Kubernetes API: ConfigMap| API
    WATCH -->|Kubernetes API: direct discovery| API
    WATCH -->|HTTP POST refresh| APP

    CM["ConfigMap mounted as file"] -->|Read file| APP
```

The file-read arrow depicts data reaching the application; it is not the application process using its own token to fetch the ConfigMap. Kubelet prepares the volume for the Pod. This mechanism differs from using Kubernetes ConfigMap PropertySource via API. [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

### 1.2. Do Not Infer Permissions from Library Names

Two applications can both have `DiscoveryClient` yet use different data sources. A direct Kubernetes client and an HTTP client pointing to Discovery Server need permissions in different places.

Similarly, adding Spring Cloud LoadBalancer does not automatically mean the application needs Kubernetes API read permissions. You must check which instance-list source LoadBalancer uses.

If the application still uses another component that calls the API—such as reading Secrets or Pod details—you cannot conclude "no API needed" just because discovery moved to HTTP. Audit all actual call paths.

In Configuration Watcher's HTTP flow, the watcher finds instances via discovery and sends POSTs to refresh endpoints. Therefore, do not strip the watcher's discovery permissions just because the business application uses Discovery Server. [Spring Cloud Kubernetes: HTTP implementation](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html#_http_implementation).

## 2. Three Identities, Three Permission Contracts

The lab uses the `orders-rbac-lab` namespace:

| Component | ServiceAccount | Kubernetes API per Contract |
| --- | --- | --- |
| Application `orders-api` | `orders-app` | Does not read Kubernetes business resources |
| Discovery Server | `orders-discovery-server` | Reads Pods, Services, Endpoints in the lab namespace |
| Configuration Watcher | `orders-config-watcher` | Reads ConfigMaps and discovery resources in the lab namespace |

Read operations for the server and watcher in the example are `get`, `list`, `watch`. The Endpoints-based discovery resource set is described in Spring Cloud Kubernetes documentation; when switching clients or features, re-verify specific requirements. [Spring Cloud Kubernetes: Security Configurations Inside Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html).

Desired permission matrix:

| Operation in Lab Namespace | Application | Discovery Server | Watcher |
| --- | --- | --- | --- |
| Read Pods, Services, Endpoints via API | No | Yes | Yes |
| Read or watch ConfigMaps via API | No | No | Yes |
| Read Secrets via API | No | No | No |
| Create, modify, or delete ConfigMaps | No | No | No |
| Create or modify Deployments | No | No | No |
| Modify RBAC resources | No | No | No |
| Read resources in another namespace | No | No | No |
| Read Nodes | No | No | No |
| Lease operations | No | No | No |

The deployment identity is responsible for creating Deployments and publishing configuration. Runtime identities do not need permission to modify ConfigMaps just because they need to receive new configuration.

Resources listed in a Role represent the actual limit of the lab. For instance, `list configmaps` permission for the watcher allows reading ConfigMaps across the namespace, not only the single source the watcher selects by label.

## 3. Three Control Layers Do Not Substitute for Each Other

| Access Path | Primary Control Component | Example |
| --- | --- | --- |
| From Pod to Kubernetes API | Kubernetes authentication and RBAC | Watcher allowed to `watch configmaps` |
| From application to Discovery Server | Discovery Server HTTP policy and network path | Who may read the service catalog |
| From watcher to Actuator | Endpoint configuration, HTTP auth, and network path | Who may POST refresh |
| From process to broker if using Bus | Broker authentication and ACLs | Publish or consume permissions |

A RoleBinding does not configure an application's HTTP call permissions. Nor is there a default mechanism making Discovery Server use each HTTP caller's ServiceAccount to call Kubernetes on that caller's behalf.

Important consequence: Discovery Server can read a broader scope than the application. If the HTTP endpoint returns that data to every caller, the application can still obtain the information through the server, even though the application's ServiceAccount lacks direct API read permissions.

Separating ServiceAccounts reduces distribution of Kubernetes credentials; simultaneously define the scope of data the server is allowed to return to callers.

For Actuator, exposing endpoints and protecting access must be configured in the application. Do not treat `management.endpoints.web.exposure.include` as an authentication rule. [Spring Boot: Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

NetworkPolicy controls connectivity according to capabilities supported by the network plugin. Standard policies use selectors like Pod and namespace; they do not natively inspect ServiceAccounts to authenticate POST refresh requests. [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

## 4. RBAC Lab: Three ServiceAccounts and Independent Permissions

### 4.1. Prerequisites and Scope

The RBAC portion of the lab can be verified before deploying applications. You need `kubectl` pointing to the right lab cluster, an identity allowed to create the corresponding resources, and impersonation rights to run the checks in section 7.

The workload configuration sections later use Pod template snippets to merge into a Deployment that already has an appropriate image. Examples focus on permission boundaries and do not replace preparing images and HTTP security configuration for your project.

The lab uses Endpoints to match the permission set below. If choosing EndpointSlice, update the client and API group accordingly as in section 9.

### 4.2. Create the Identities

Save the following example content as `separate-identities.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orders-rbac-lab
---
apiVersion: v1
kind: Namespace
metadata:
  name: orders-rbac-outside
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-app
  namespace: orders-rbac-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-discovery-server
  namespace: orders-rbac-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-config-watcher
  namespace: orders-rbac-lab
automountServiceAccountToken: false
```

All three ServiceAccounts disable automatic credential mounting by default. Whichever Pod truly needs the Kubernetes API will explicitly re-enable it in its Pod template.

### 4.3. Dedicated Role for Discovery Server

Save as `discovery-permissions.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-discovery-read
  namespace: orders-rbac-lab
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-discovery-read
  namespace: orders-rbac-lab
subjects:
  - kind: ServiceAccount
    name: orders-discovery-server
    namespace: orders-rbac-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-discovery-read
```

Do not add `configmaps` or `secrets` to this role just to fix an error originating from another component.

### 4.4. Separate Watcher Source-Watching and Target-Discovery Permissions

Save as `watcher-permissions.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-watch-config
  namespace: orders-rbac-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-watch-config
  namespace: orders-rbac-lab
subjects:
  - kind: ServiceAccount
    name: orders-config-watcher
    namespace: orders-rbac-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-watch-config
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-watcher-discovery-read
  namespace: orders-rbac-lab
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-watcher-discovery-read
  namespace: orders-rbac-lab
subjects:
  - kind: ServiceAccount
    name: orders-config-watcher
    namespace: orders-rbac-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-watcher-discovery-read
```

The watcher receives the union of both permission sets. The two discovery Roles have identical rules in the lab yet use distinct names so changes for the watcher do not automatically alter Discovery Server's contract.

You can share one Role for intentionally identical permission sets, but then you must track every affected binding whenever that Role is edited.

The `orders-app` application has no Kubernetes API-reading RoleBinding in this design.

Apply:

```powershell
kubectl apply -f separate-identities.yaml
kubectl apply -f discovery-permissions.yaml
kubectl apply -f watcher-permissions.yaml
kubectl get serviceaccounts -n orders-rbac-lab
kubectl get roles,rolebindings -n orders-rbac-lab
```

## 5. Attach Identities to the Right Workloads

### 5.1. Business Application

Pod template portion of `orders-api`:

```yaml
spec:
  template:
    spec:
      serviceAccountName: orders-app
      automountServiceAccountToken: false
      containers:
        - name: application
          # Keep the image and remaining fields of the application Deployment.
          env:
            - name: SPRING_CONFIG_IMPORT
              value: "file:/etc/orders/application.yaml"
          volumeMounts:
            - name: runtime-config
              mountPath: /etc/orders
              readOnly: true
      volumes:
        - name: runtime-config
          configMap:
            name: orders-api
```

This is a snippet to merge into a Deployment, not a complete Deployment manifest. Do not mount using `subPath` if you need to receive file updates from the ConfigMap volume.

An illustrative ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api
  namespace: orders-rbac-lab
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "orders-api"
data:
  application.yaml: |
    demo:
      revision: orders-r1
      max-batch-size: 20
```

The application image selects the HTTP discovery starter:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-discoveryclient</artifactId>
</dependency>
```

The version is managed by the project's compatible BOM. Do not simultaneously bring in a direct Kubernetes client just to use the same discovery functionality.

Packaged application configuration can contain:

```yaml
spring:
  application:
    name: orders-api
  cloud:
    kubernetes:
      discovery:
        enabled: true
        discovery-server-url: http://orders-discovery-server
      config:
        enabled: false
      secrets:
        enabled: false
```

The URL assumes Service `orders-discovery-server` serves HTTP on port 80 in the same namespace. The `discovery-server-url` property specifies where the HTTP client fetches data. [Spring Cloud Kubernetes: Common application properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

This option does not use `kubernetes:` import in the application. If that import remains, or another component still needs the API, disabling the token will cause errors; remove unused call paths cleanly.

### 5.2. Discovery Server

Pod template portion:

```yaml
spec:
  template:
    spec:
      serviceAccountName: orders-discovery-server
      automountServiceAccountToken: true
```

Namespace-restricted server configuration:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - orders-rbac-lab
        use-endpoint-slices: false
      config:
        enabled: false
      secrets:
        enabled: false
```

With HTTP DiscoveryClient, resource read scope must be configured on the server. Setting namespaces on the HTTP client application does not narrow Discovery Server's Kubernetes API requests. [Spring Cloud Kubernetes: DiscoveryClient namespace selection](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

### 5.3. Configuration Watcher

Pod template portion:

```yaml
spec:
  template:
    spec:
      serviceAccountName: orders-config-watcher
      automountServiceAccountToken: true
```

Scope configuration portion for the watcher:

```yaml
spring:
  cloud:
    kubernetes:
      reload:
        namespaces:
          - orders-rbac-lab
      discovery:
        all-namespaces: false
        namespaces:
          - orders-rbac-lab
        use-endpoint-slices: false
      secrets:
        enabled: false
      configuration:
        watcher:
          ha:
            enabled: false
```

Keep images and libraries aligned with your chosen version set, and cross-check configuration properties against that version.

`automountServiceAccountToken` on the Pod takes precedence over the setting on the ServiceAccount. `serviceAccountName` must be set in the Pod template; changing the identity of an existing Pod requires creating a new Pod, usually via a Deployment rollout. [Kubernetes: Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

## 6. Refresh Permission Is Not Configuration Publishing Permission

In this lesson's model:

```text
Deployment identity:
  creates or updates ConfigMaps

Configuration Watcher:
  reads events and config sources
  locates target instances
  requests the application to refresh

Application:
  reads mounted configuration files
  updates consumers via the designed refresh mechanism
```

The watcher does not need `patch configmaps` permission just to send notifications. Discovery Server does not need permission to modify Deployments to observe new instances. The application does not need Pod read permissions for kubelet to execute HTTP readiness probes against it.

For HTTP refresh, determine separately:

- Which endpoint is exposed and on which port.
- How the watcher authenticates when calling the endpoint.
- Whether other callers are rejected.
- Whether the watcher can reach every instance address returned by discovery.
- The mechanism for recreating beans or applying configuration inside the application.

Do not send a Kubernetes token to an application endpoint assuming the endpoint natively understands ServiceAccount identities. If designing workload-token HTTP authentication, you need an explicit authentication, audience, and authorization contract; that is a separate integration.

New configuration may appear in the volume after a delay before consumers apply it. A successful POST refresh and applied configuration are two separate pieces of evidence.

When choosing Bus notifications, replace the HTTP call path with the event stream and appropriate broker permissions. Do not assume all watcher discovery permissions can be dropped: whether targets are looked up via discovery still depends on target selection and the deployed version's implementation.

## 7. Independently Verify Each ServiceAccount

### 7.1. Check Identities on Pods

After assembling configurations and deploying all three workloads:

```powershell
kubectl get pods -n orders-rbac-lab -o 'custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName,PHASE:.status.phase'
```

Results must clearly distinguish:

| Workload | ServiceAccount on Pod |
| --- | --- |
| `orders-api` | `orders-app` |
| `orders-discovery-server` | `orders-discovery-server` |
| `orders-config-watcher` | `orders-config-watcher` |

Inspect every replica, even during rollout. Editing a manifest while still observing an old Pod can lead to wrong conclusions about the active identity.

No token printing is needed for this step. For Pods needing the API, additionally inspect mount configuration and verify the client uses appropriate in-cluster credentials.

### 7.2. Build a Check Matrix Using Impersonation

The runner must be permitted to impersonate the identities and groups used in the test. If impersonation errors occur, fix that first; do not record them as `no` results for the application identity.

PowerShell example:

```powershell
$labNamespace = 'orders-rbac-lab'

$subjects = [ordered]@{
    application = 'orders-app'
    discovery = 'orders-discovery-server'
    watcher = 'orders-config-watcher'
}

$identityGroups = @(
    '--as-group=system:authenticated'
    '--as-group=system:serviceaccounts'
    '--as-group=system:serviceaccounts:orders-rbac-lab'
)

$checks = @(
    @{ Name = 'list services'; Verb = 'list'; Resource = 'services'; Namespace = $labNamespace }
    @{ Name = 'watch endpoints'; Verb = 'watch'; Resource = 'endpoints'; Namespace = $labNamespace }
    @{ Name = 'list pods'; Verb = 'list'; Resource = 'pods'; Namespace = $labNamespace }
    @{ Name = 'watch configmaps'; Verb = 'watch'; Resource = 'configmaps'; Namespace = $labNamespace }
    @{ Name = 'list secrets'; Verb = 'list'; Resource = 'secrets'; Namespace = $labNamespace }
    @{ Name = 'patch configmaps'; Verb = 'patch'; Resource = 'configmaps'; Namespace = $labNamespace }
    @{ Name = 'create deployments'; Verb = 'create'; Resource = 'deployments.apps'; Namespace = $labNamespace }
    @{ Name = 'create rolebindings'; Verb = 'create'; Resource = 'rolebindings.rbac.authorization.k8s.io'; Namespace = $labNamespace }
    @{ Name = 'list services outside'; Verb = 'list'; Resource = 'services'; Namespace = 'orders-rbac-outside' }
)

$results = foreach ($subjectEntry in $subjects.GetEnumerator()) {
    $subjectIdentity = "system:serviceaccount:$($labNamespace):$($subjectEntry.Value)"

    foreach ($check in $checks) {
        $verb = $check.Verb
        $resource = $check.Resource
        $targetNamespace = $check.Namespace

        $decision = kubectl auth can-i $verb $resource --namespace=$targetNamespace --as=$subjectIdentity @identityGroups

        [pscustomobject]@{
            Component = $subjectEntry.Key
            Check = $check.Name
            Allowed = $decision
        }
    }
}

$results | Format-Table -AutoSize
```

Expected results:

| Check | application | discovery | watcher |
| --- | --- | --- | --- |
| `list services` | no | yes | yes |
| `watch endpoints` | no | yes | yes |
| `list pods` | no | yes | yes |
| `watch configmaps` | no | no | yes |
| `list secrets` | no | no | no |
| `patch configmaps` | no | no | no |
| `create deployments` | no | no | no |
| `create rolebindings` | no | no | no |
| `list services outside` | no | no | no |

`kubectl auth can-i` checks permission for the specified action. Using `--as` and corresponding groups verifies effective permissions of each identity without pulling tokens from Pods. [Kubernetes: kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Additionally check cluster-level permissions and the default identity:

```powershell
$watcherIdentity = 'system:serviceaccount:orders-rbac-lab:orders-config-watcher'
$discoveryIdentity = 'system:serviceaccount:orders-rbac-lab:orders-discovery-server'

kubectl auth can-i list services --all-namespaces --as=$watcherIdentity @identityGroups
kubectl auth can-i list nodes --as=$discoveryIdentity @identityGroups
kubectl auth can-i get leases.coordination.k8s.io -n orders-rbac-lab --as=$watcherIdentity @identityGroups
kubectl auth can-i list services -n orders-rbac-lab --as=system:serviceaccount:orders-rbac-lab:default @identityGroups
```

All four results must be `no` per the lab contract.

If an unexpected `yes` appears, search for other bindings granting permissions directly or via groups. RBAC permissions are additive; a narrow Role does not override broad permissions granted elsewhere. [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#api-objects).

## 8. Verify Runtime Behavior Alongside RBAC Verification

Correct permissions are a necessary condition for call paths to work. Additional evidence from real processes is required.

### 8.1. Discovery Server Works Under Its Own Identity

In one terminal:

```powershell
kubectl port-forward service/orders-discovery-server -n orders-rbac-lab 18761:80
```

In another terminal, using the authentication method configured on the lab Discovery Server, call:

```http
GET http://127.0.0.1:18761/apps/orders-api
```

This path returns instance details for the corresponding service name. Cross-check against ready Pods and expected Service selectors rather than checking only HTTP `200`.

Next, call a business path or probe endpoint of the application using HTTP DiscoveryClient. That the application still discovers instances while its ServiceAccount is denied `list services` is evidence consistent with the intermediary architecture.

A GET to Discovery Server from an operator's machine does not prove the application inside the Pod has network connectivity and valid HTTP credentials; verify the call path from the application itself.

### 8.2. Watcher Receives Changes and Picks the Right Targets

Using the deployment identity, update the revision of ConfigMap `orders-api`, then collect:

| Evidence | What Is Verified |
| --- | --- |
| Watcher watch events or logs | Watcher observed the change |
| Instance selection logs | Watcher-side discovery found the right targets |
| POST refresh result | Application endpoint accepted the notification |
| Revision from consumer in app | Consumer applied the new configuration |
| Identity of each Pod | No missed replicas or confused workloads |

The observation endpoint on the application should return only public lab data, for example:

```json
{
  "pod": "orders-api-example",
  "revision": "orders-r2",
  "maxBatchSize": 30
}
```

The revision should come from the consumer actually using the configuration—such as a policy in refresh scope—rather than echoing the latest revision from the API and treating that as application state.

If the application has multiple replicas, inspect each Pod. Multiple requests through a Service can repeatedly hit the same backend; that is insufficient to conclude all replicas updated.

### 8.3. Intentionally Revoke One Permission Group in the Lab

Test isolating impact by removing the **watcher's ConfigMap-watching binding**:

```powershell
kubectl delete rolebinding orders-watch-config -n orders-rbac-lab
kubectl auth can-i watch configmaps -n orders-rbac-lab --as=$watcherIdentity @identityGroups
kubectl auth can-i list services -n orders-rbac-lab --as=$discoveryIdentity @identityGroups
```

Expected:

```text
no
yes
```

An existing watch session may stay alive; revoking permissions does not purge cached data. To test establishing a new watch in the lab, restart only the watcher Deployment to observe the new error.

Meanwhile, Discovery Server retains its own permission set. The application can continue serving with its held configuration, though this does not prove it will receive new configuration.

Restore the exact binding:

```powershell
kubectl apply -f watcher-permissions.yaml
kubectl auth can-i watch configmaps -n orders-rbac-lab --as=$watcherIdentity @identityGroups
```

Wait for the watcher to re-establish observation and then make a new config change to test further. Do not assume the watcher will replay all missed notifications.

You can run a symmetric test on Discovery Server's binding. When testing, account for caches and existing connections: discovery errors may not surface immediately on every application request.

## 9. Adjust Permissions When Architecture Changes

### 9.1. Application Switches to Reading ConfigMaps via API

If `orders-api` drops the file mount and uses a PropertySource calling the Kubernetes API, the `orders-app` identity needs an appropriate configuration-reading permission set.

How to update:

1. Determine source names, namespace, and client read mode.
2. Create a dedicated Role and RoleBinding for `orders-app`.
3. Provision in-cluster credentials to Pods needing the API.
4. Verify startup, refresh, and negative tests.
5. Keep the application without config-modification or discovery permissions if still using HTTP discovery.

Do not attach the application to the watcher's ServiceAccount just because both read ConfigMaps.

### 9.2. Switch from Endpoints to EndpointSlice

If clients are configured to use EndpointSlice, the corresponding permissions belong to a different API group:

```yaml
rules:
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

Add this only to components that actually use that client. `endpoints` permission in the core API group does not include `endpointslices`. [Spring Cloud Kubernetes: EndpointSlice support](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

After migrating, evaluate removing the old permission if no client still uses it.

### 9.3. Watching Secrets

If Secrets need to be watched, first determine which watcher is permitted to see the data and what scope it requires. `list` or `watch` on Secrets can expose contents, not merely metadata. [Kubernetes: RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/#listing-secrets).

You may need to split watchers by application group or trust tier instead of granting broad Secret read permissions to one shared watcher.

An application receiving Secrets via volume does not necessarily need API Secret read permissions. However, a process with the volume mounted can still read the file contents: lacking API permissions does not mean lacking access to data delivered through another path.

### 9.4. Enabling HA or Leader Election

When enabling HA, check which lock type your watcher version uses and which operations are needed. If using Lease, permissions belong to `coordination.k8s.io`.

Grant this permission to the watcher within the lock's scope—do not carry it over to the application or Discovery Server. A read-only config Role is not a complete permission set for every operating mode.

### 9.5. Expanding to Multiple Namespaces

If only a finite list of namespaces is needed, consider a Role or a ClusterRole reused via RoleBindings in each namespace. Do not default to a ClusterRoleBinding to fix an error in a second namespace.

Watcher source configuration and discovery configuration must match the granted scope. If the controller sends cluster-wide requests, individual RoleBindings will not turn that request into a permission-filtered list.

## 10. Designs That Break Separation

### Using Three Role Names with Only One ServiceAccount

If the same ServiceAccount is bound to all three Roles and used for every Pod, every process using that identity receives the union of permissions. Three Role names do not create three runtime boundaries.

### Separating ServiceAccounts Yet Binding Permissions to a Shared Group

A binding to the `system:serviceaccounts:orders-rbac-lab` group can grant permissions to all three identities. Check group-based grants when evaluating the effectiveness of separation.

### Disabling Token Mount and Assuming Permissions Are Revoked

`automountServiceAccountToken: false` controls automatic credential mounting; it does not delete RoleBindings. Both credential delivery and authorization policy must be managed.

### Giving Applications Workload Creation Rights or Deployment Credentials

Permission to create Pods can allow using another ServiceAccount or mounting data in the namespace. Therefore, do not include workload creation rights in the runtime contract just for troubleshooting convenience.

When workloads have different trust levels, namespace separation and Pod deployment controls should also be considered. Separating ServiceAccounts within the same namespace does not replace those boundaries. [Kubernetes: Workload creation risks](https://kubernetes.io/docs/concepts/security/rbac-good-practices/#workload-creation).

### Blaming RBAC for Every Error

| Symptom | Layer to Inspect |
| --- | --- |
| Kubernetes API returns Forbidden | Identity, verb, resource, namespace, and bindings |
| Kubernetes API returns Unauthorized | Credentials and Kubernetes authentication |
| Discovery Server returns HTTP `401/403` | Discovery Server's HTTP policy |
| Refresh returns HTTP `401/403` | Application endpoint protection policy |
| Cannot connect to instance | Host, port, Service, networking, and readiness |
| Refresh succeeds yet behavior unchanged | File source, update timing, and consumer |
| Pod uses `default` | Pod template, rollout, and actual identity |

Determine which server returned the error before adding permissions. An HTTP `403` from Actuator is not fixed by `watch configmaps` permissions.

## 11. Workflow to Migrate from Shared Permissions to Dedicated Permissions

You can roll out changes workload by workload:

1. Tabulate actual Kubernetes requests and required data for each process.
2. Create the three ServiceAccounts and corresponding Roles and RoleBindings.
3. Update one workload's Pod template and verify both fresh startup and subsequent operation.
4. Repeat for remaining workloads, confirming every replica uses its new identity.
5. Revoke old shared bindings once no valid workload depends on them.
6. Re-verify effective permissions, the discovery path, and the configuration update flow.

While broad bindings remain, applications may keep working via old permissions. Therefore, always re-verify after removing old permissions; earlier results do not prove the new permission set is sufficient.

New permissions should accompany features that need them. If disabling Secrets, switching config sources, or moving discovery to HTTP, review which permissions can be revoked rather than only accumulating more.

## 12. Practice Exercise and Completion Criteria

Execute in a lab environment:

1. Apply the identity and RBAC manifests.
2. Run the check matrix for all three ServiceAccounts.
3. Attach the right identities to all three Deployments and verify each Pod.
4. Confirm the application uses HTTP discovery without direct `list services` permission.
5. Update the ConfigMap using the deployment identity and trace the revision to the consumer.
6. Revoke and restore the watcher's ConfigMap-watching binding.
7. Explain which permissions must change if Secrets or HA are enabled.

Acceptance table:

| Criterion | Evidence |
| --- | --- |
| Independent identities | Three workloads use the exact three ServiceAccounts |
| Application appropriately scoped | No API access per contract while still using file config and HTTP discovery |
| Discovery Server does discovery only | Reads discovery resources, does not read ConfigMaps or Secrets |
| Watcher observes the right sources | Has ConfigMap and discovery permissions needed for chosen notification style |
| No config publishing rights | All three runtime identities are denied ConfigMap modification |
| No self-escalation | Cannot create workloads or RBAC bindings |
| Correct namespace scope | Control namespace and out-of-scope requests are denied |
| HTTP checked separately | Valid callers succeed; out-of-contract callers are denied |
| End-to-end update evidence | Every target consumer reports expected revision and behavior |
| Verified revocation | Fresh checks accurately reflect permissions after changes |

Permission boundaries are defined by the identity executing requests, effective permission sets, and the data exposed by intermediary components. Keeping those three elements clear ensures the application receives only what it needs, while Discovery Server and Configuration Watcher can be operated, updated, and revoked independently.
