# Dedicated ServiceAccount for an Application

In the **RBAC Authorization** chapter of the **SPRING_CLOUD_KUBERNETES** module, the first step when allowing an application to call the Kubernetes API is to define the identity the application will use. If multiple services share the `default` ServiceAccount, a permission change made for one service can simultaneously open up permissions for other services.

This lesson builds a dedicated identity for `orders-api`, grants permission only to read ConfigMaps in the application's namespace, and verifies the actual identity and permissions. This design also separates the business application from Configuration Watcher and helps you select only the Spring Cloud Kubernetes integrations you actually need to deploy.

After this lesson, you will be able to:

- Distinguish between a ServiceAccount, a token, and RBAC-granted permissions.
- Attach a ServiceAccount to the right Pod template in a Deployment.
- Choose token mounting based on whether the application needs to call the API.
- Separate permissions for the application, the watcher, and the deployment system.
- Verify both allowed operations and operations that must be denied.

## 1. ServiceAccount Answers "Who Is Calling the Kubernetes API?"

A ServiceAccount is an identity for a workload. It belongs to a namespace; two ServiceAccounts with the same name in two different namespaces are two distinct identities. When a Pod does not specify `serviceAccountName`, Kubernetes uses the `default` ServiceAccount of that namespace. [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

For example, the application identity in this lesson is:

```text
Namespace:            team-orders
ServiceAccount:       orders-api
Authentication name:  system:serviceaccount:team-orders:orders-api
```

The authentication name following the pattern above is what Kubernetes uses for the ServiceAccount. A ServiceAccount also belongs to groups such as `system:serviceaccounts` and `system:serviceaccounts:team-orders`; therefore, permissions granted via groups must be accounted for when evaluating effective permissions. [Kubernetes: Service account authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#service-account-tokens).

Three components have different responsibilities:

| Component | Question Resolved | Example |
| --- | --- | --- |
| ServiceAccount | What is the workload identity? | `orders-api` in `team-orders` |
| Token | What authentication proof does the request present? | Bearer token issued to the Pod |
| Role and RoleBinding | Which operations can the identity perform? | Read ConfigMaps in `team-orders` |

Creating a ServiceAccount does not grant permission to read ConfigMaps. Naming a ServiceAccount the same as `spring.application.name` does not automatically create a link between Spring and Kubernetes either. The link must be declared in the Pod and in RBAC.

```mermaid
flowchart LR
    P["Pod of orders-api"] -->|serviceAccountName| SA["ServiceAccount orders-api"]
    P -->|Request with token| API["Kubernetes API server"]
    API --> AUTH["Authenticate identity"]
    AUTH --> RBAC["Check permissions"]
    B["RoleBinding"] --> RBAC
    R["Role to read ConfigMaps"] --> B
    SA --> B
    RBAC --> CM["ConfigMap allowed to read"]
```

A ServiceAccount does not replace customer login accounts in Spring Security. User permission to call `GET /orders` and the process's permission to read a Kubernetes ConfigMap are two separate concerns.

## 2. "Dedicated" Is Defined by Workload Responsibility

In a system with a business application, a watcher, and a deployment pipeline, you should start with three identities:

| Workload | Suggested ServiceAccount | Expected Responsibility |
| --- | --- | --- |
| Business application | `orders-api` | Read the configuration the application actually needs |
| Configuration Watcher | `orders-config-watcher` | Watch configuration sources and find targets according to the chosen notification mechanism |
| Deployment pipeline | Dedicated deployment identity | Create or update resources per the release workflow |

These are design suggestions for this lesson, not mandatory names required by Spring Cloud Kubernetes.

An application does not need permission to create a Deployment just because it runs inside a Deployment. Similarly, the watcher having `watch` permission does not mean every application receiving refresh notifications needs that permission.

If the application uses DiscoveryClient to call the API directly, evaluate discovery resources. If the application only calls the DNS name of a Kubernetes Service, no API discovery read requirement arises from that HTTP call itself. Spring Cloud LoadBalancer must also be evaluated based on the instance list source you actually choose. [Spring Cloud Kubernetes: DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Replicas of the same Deployment typically share a ServiceAccount because they share the same responsibility. You do not need to create a separate ServiceAccount for every Pod. When two workloads have different permissions or need independent revocation, sharing a ServiceAccount should be reconsidered.

A dedicated ServiceAccount narrows the blast radius, but it does not guarantee least privilege on its own. If the new identity is still bound to `cluster-admin`, renaming it does not solve the over-permission problem. Kubernetes recommends scoping permissions to actual needs and avoiding broad permissions for workloads. [Kubernetes: RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

## 3. Design a Permission Contract Before Writing Manifests

The lab chooses a specific requirement:

> `orders-api` reads configuration from the Kubernetes API at startup, in the `team-orders` namespace. The application does not read Secrets, does not perform direct discovery, and does not watch configuration changes itself.

Permission contract of the lab:

| Operation | Required Result | Reason |
| --- | --- | --- |
| `get` ConfigMap | Allow in `team-orders` | Supports reading a specific resource |
| `list` ConfigMap | Allow in `team-orders` | Supports the batch read mode in the example |
| `watch` ConfigMap | Deny | The lab does not run an in-app watcher yet |
| Read Secret | Deny | The lab does not fetch secret config via API |
| Create or modify ConfigMap | Deny | Publishing config belongs to the deployment workflow |
| Read ConfigMap in another namespace | Deny | Outside the application's scope |
| List Nodes | Deny | Cluster-level resources are not needed |

The Spring example below uses the `BATCH` mode of Spring Cloud Kubernetes 5.1.x. The documentation distinguishes `BATCH`, which requires namespace list permission, from `SINGLE` for reading by name. Do not copy the `read-type` property to older versions without checking support. [Spring Cloud Kubernetes: ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

An explicit trade-off to accept: the Role in the lab allows listing **every ConfigMap in the `team-orders` namespace**, not just the `orders-api` ConfigMap. Which sources Spring configuration chooses to load does not narrow the identity's RBAC permissions.

If a security requirement allows reading only a single ConfigMap, you must simultaneously choose a compatible access mechanism and write a name-restricted Role. Section 9 explains the limits of that approach.

## 4. Create a ServiceAccount and Bind Permissions in One Namespace

The manifests in this lesson are illustrative content for learners to apply on a lab cluster. You need `kubectl`, the right context, and a deployment account with sufficient permissions to create the corresponding resources. Do not run these using the runtime account of `orders-api`.

Save the following content as a lab manifest, for example `orders-identity.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-orders
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: team-orders
  labels:
    app.kubernetes.io/name: orders-api
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-api-config-reader
  namespace: team-orders
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-api-config-reader
  namespace: team-orders
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: team-orders
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-api-config-reader
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api
  namespace: team-orders
data:
  demo.banner: "orders-from-kubernetes-api"
```

Apply using the deployment identity:

```powershell
kubectl apply -f orders-identity.yaml
kubectl get serviceaccount orders-api -n team-orders
kubectl describe role orders-api-config-reader -n team-orders
kubectl describe rolebinding orders-api-config-reader -n team-orders
```

Important fields in the example:

- `subjects` specifies the ServiceAccount receiving permissions.
- `roleRef` specifies the permission set being bound.
- The RoleBinding's namespace is the scope where the binding grants permissions.
- `apiGroups: [""]` specifies the core API group containing ConfigMaps.

A RoleBinding can reference a Role in the same namespace or a ClusterRole. Using a ClusterRole via a RoleBinding still restricts namespaced resource permissions to the binding's namespace; just seeing the word "ClusterRole" does not mean that binding grants permissions across all namespaces. [Kubernetes: RoleBinding and ClusterRoleBinding](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#rolebinding-and-clusterrolebinding).

The lab uses a Role to directly express single-namespace scope, without needing a ClusterRoleBinding.

## 5. Attach the ServiceAccount to the Right Pod Template

### 5.1. Prepare the Spring Application

The example assumes the Spring Boot project already uses a BOM compatible with Spring Cloud Kubernetes 5.1.x. Pick a Kubernetes client, here Fabric8; the relevant dependencies include:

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

Packaged configuration in `application.yaml`:

```yaml
spring:
  application:
    name: orders-api
  config:
    import: "kubernetes:"
  cloud:
    discovery:
      enabled: false
    kubernetes:
      config:
        enabled: true
        name: orders-api
        read-type: BATCH
        fail-fast: true
      secrets:
        enabled: false
```

`spring.config.import: "kubernetes:"` activates loading Kubernetes PropertySources via Config Data. [Spring Cloud Kubernetes: PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

The lesson uses `fail-fast` so configuration access errors are not masked by a startup that only uses local values. Keep the value `orders-from-kubernetes-api` only in the lab ConfigMap, without simultaneously declaring the same value via environment variables or packaged files.

You can add a controller to an existing Spring Boot application:

```java
package com.example.orders;

import java.util.Map;

import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ConfigEvidenceController {

    private final Environment environment;

    public ConfigEvidenceController(Environment environment) {
        this.environment = environment;
    }

    @GetMapping("/demo/config")
    public Map<String, String> config() {
        return Map.of(
                "application", environment.getRequiredProperty(
                        "spring.application.name"),
                "banner", environment.getRequiredProperty("demo.banner")
        );
    }
}
```

The controller only returns the lab's public marker. Do not use an approach that dumps the entire Environment to inspect configuration when the application contains sensitive data.

### 5.2. Deployment Using the Created Identity

Build an image from the application above and replace `registry.example.com/learning/orders-api:sa-lab` with a real image that the cluster can pull:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: team-orders
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: true
      containers:
        - name: application
          image: registry.example.com/learning/orders-api:sa-lab
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          readinessProbe:
            httpGet:
              path: /demo/config
              port: http
            initialDelaySeconds: 10
            periodSeconds: 5
```

Save the Deployment manifest as `orders-deployment.yaml` and apply it:

```powershell
kubectl apply -f orders-deployment.yaml
kubectl rollout status deployment/orders-api -n team-orders --timeout=120s
```

The right field location is `spec.template.spec.serviceAccountName`. If you create the ServiceAccount and RoleBinding but omit this field, Pods will still run as `default`.

In the example, the ServiceAccount sets `automountServiceAccountToken: false` as the default; the Pod that needs the API explicitly sets `true`. When both specify it, the Pod's setting takes precedence. Changing the ServiceAccount of an existing Pod requires creating a new Pod; with a Deployment, update the Pod template to trigger a rollout. [Kubernetes: Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

Updating a Role or RoleBinding does not require renaming the ServiceAccount or copying a new token into the image. It is a policy change applied to subsequent authorization checks.

## 6. Tokens Issued to Pods and How to Use Them

On modern Kubernetes clusters, tokens automatically issued to Pods use the TokenRequest mechanism and projected volumes, have an expiration, and are rotated by kubelet. You do not need to create a static token Secret to start the lab; a `SECRETS` column of `0` on the ServiceAccount does not prove a Pod lacks credentials. [Kubernetes: ServiceAccount token volume projection](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#serviceaccount-token-volume-projection).

Familiar in-cluster paths:

```text
/var/run/secrets/kubernetes.io/serviceaccount/token
/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
/var/run/secrets/kubernetes.io/serviceaccount/namespace
```

A Kubernetes client can use the token for authentication, the CA to verify the API server certificate, and the namespace information to choose scope. Let the client use in-cluster configuration instead of packaging an administrative kubeconfig into the container. [Kubernetes: Accessing the API from a Pod](https://kubernetes.io/docs/tasks/run-application/access-api-from-pod/).

Tokens have an audience and an expiration; if you configure a projected token for an external service outside the cluster, the audience must match the verifier. Do not assume a token intended for an external service also works with the Kubernetes API. [Kubernetes: Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/#serviceaccounttoken-projected-volumes).

In operations, avoid:

- Writing tokens into logs, HTTP responses, or source repositories.
- Reading the token once and keeping it indefinitely in a static variable when writing a custom HTTP client.
- Creating long-lived tokens to work around a client that does not handle rotation.
- Mounting an operator's administrative credentials into the application.

Setting `automountServiceAccountToken: false` only controls automatic credential mounting. It does not delete RoleBindings, does not revoke permissions, and does not guarantee a Pod cannot obtain credentials via another mechanism.

## 7. Verify Identity and Actual Permissions

Two layers of evidence are required: running resources carry the right identity, and that identity has the right permissions. A single `yes` line from `can-i` does not prove the application successfully loaded the ConfigMap.

### 7.1. Check Every Replica

```powershell
kubectl get deployment orders-api -n team-orders -o 'jsonpath={.spec.template.spec.serviceAccountName}'
kubectl get pods -n team-orders -l app=orders-api -o 'custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName,PHASE:.status.phase'
```

Require both current Pods to show `SA=orders-api`. Checking the Pod list helps catch an incomplete rollout or another workload sharing the same label.

Verify configuration readiness and status with:

```powershell
kubectl get pods -n team-orders -l app=orders-api
kubectl logs deployment/orders-api -n team-orders --all-pods=true --tail=100
```

If your `kubectl` version does not support `--all-pods` for logs, take each Pod name from the previous command and read each Pod's logs individually.

### 7.2. Check Permissions via Impersonation

The following commands run on an operator's machine using an account permitted to impersonate the corresponding identity and groups. If you get an error forbidding impersonation, that is a limitation of the testing account, not the application's permission result.

Set PowerShell variables:

```powershell
$appIdentity = 'system:serviceaccount:team-orders:orders-api'
$identityGroups = @(
    '--as-group=system:authenticated'
    '--as-group=system:serviceaccounts'
    '--as-group=system:serviceaccounts:team-orders'
)
```

Test the designed permissions:

```powershell
kubectl auth can-i get configmaps/orders-api -n team-orders --as=$appIdentity @identityGroups
kubectl auth can-i list configmaps -n team-orders --as=$appIdentity @identityGroups
kubectl auth can-i watch configmaps -n team-orders --as=$appIdentity @identityGroups
kubectl auth can-i get secrets -n team-orders --as=$appIdentity @identityGroups
kubectl auth can-i create configmaps -n team-orders --as=$appIdentity @identityGroups
kubectl auth can-i list configmaps -n kube-system --as=$appIdentity @identityGroups
kubectl auth can-i list nodes --as=$appIdentity @identityGroups
kubectl auth can-i list configmaps -n team-orders --as=system:serviceaccount:team-orders:default @identityGroups
```

Expected results, in exact order:

```text
yes
yes
no
no
no
no
no
no
```

`kubectl auth can-i` queries the authorization system about a specific operation; `--as` and `--as-group` enable testing via impersonation. These commands do not read tokens from the Pod. [Kubernetes: kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

If an expected `no` becomes `yes`, look for another binding granting that permission, including group bindings. RBAC permissions are additive and there is no `deny` rule; adding a narrow Role does not cancel broad permissions from another binding. [Kubernetes: RBAC API objects](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#api-objects).

### 7.3. Confirm the Application Reads Configuration

In one terminal window:

```powershell
kubectl port-forward deployment/orders-api -n team-orders 18080:8080
```

In another window:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/demo/config'
```

The output should contain:

```json
{
  "application": "orders-api",
  "banner": "orders-from-kubernetes-api"
}
```

Port-forwarding to a Deployment picks one Pod. To verify both replicas, take each Pod name from section 7.1, port-forward `pod/<pod-name>` one by one, and repeat the request.

This evidence is meaningful when the marker does not exist in any other configuration source and the application runs the freshly built image. It confirms the lab's configuration read path; it does not prove that updating the ConfigMap will automatically refresh beans or update all replicas simultaneously.

This sample does not deploy a watcher. To test runtime updates, you need to add that mechanism with its own identity and criteria verifying that each consumer has applied the configuration.

## 8. When the Application Does Not Need to Call the Kubernetes API

Another option for `orders-api` is receiving configuration through a ConfigMap volume and calling other services via DNS. Once API-requiring components are removed from the application, you can keep the dedicated ServiceAccount while omitting the ConfigMap-reading RoleBinding and disabling automatic token mounting.

The Pod template can contain:

```yaml
spec:
  serviceAccountName: orders-api
  automountServiceAccountToken: false
  containers:
    - name: application
      image: registry.example.com/learning/orders-api:file-config
      env:
        - name: SPRING_CONFIG_IMPORT
          value: "file:/etc/orders/application.yaml"
      volumeMounts:
        - name: application-config
          mountPath: /etc/orders
          readOnly: true
  volumes:
    - name: application-config
      configMap:
        name: orders-file-config
```

This is an alternative approach, not something to add onto the API-based Deployment in section 5. The image for this approach must omit the `kubernetes:` import and other features requiring the Kubernetes API.

The corresponding ConfigMap has an `application.yaml` key, for instance:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-file-config
  namespace: team-orders
data:
  application.yaml: |
    demo:
      banner: orders-from-mounted-file
```

With a volume, kubelet prepares the data for the Pod; the application process reads the file. Reading that file does not require granting `get configmaps` to the application's ServiceAccount. Updating the mounted file also does not mean Spring automatically reloads the Environment or recreates beans. [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Choose this approach when the file mechanism and rollout workflow already satisfy your needs. There is no need to add a Kubernetes API client just so the application knows it is running inside a cluster.

## 9. Name Restrictions and Common Scope Changes

### 9.1. Reading Only One ConfigMap via API

If the client truly sends only read requests by name, you can design an alternative Role:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-api-config-reader
  namespace: team-orders
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-api"]
    verbs: ["get"]
```

This Role fits a contract that only `GET`s the `orders-api` ConfigMap. Do not apply it as-is to the lab's `BATCH` mode. You must switch to a compatible read mechanism and account for profile-specific source names if the application uses them.

`resourceNames` does not turn a namespace-wide list request into a single-resource read request. For `list` or `watch` restricted by name, the client must send a matching `metadata.name` field selector; a label selector matching an application label does not substitute for this condition. [Kubernetes: Referring to resources](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#referring-to-resources).

### 9.2. Reading Configuration in Another Namespace

Suppose the application stays in `team-orders` while the configuration moves to `shared-config`. The scope design must become:

```text
ServiceAccount: team-orders/orders-api

Role:           shared-config/orders-api-config-reader
RoleBinding:    shared-config/orders-api-config-reader

RoleBinding subject:
  kind: ServiceAccount
  name: orders-api
  namespace: team-orders
```

At the same time, you must update the client's source namespace. Changing only the RoleBinding while the client still reads `team-orders` will not automatically redirect requests to the new namespace.

Do not switch to a ClusterRoleBinding just to solve a case of reading in a second namespace. Keep permissions anchored to the namespace containing the data to be read.

### 9.3. Enabling Additional Spring Cloud Kubernetes Features

Before each feature change, add to the permission requirement table:

| Change | What to Determine |
| --- | --- |
| Read Secret via API | Which Secrets, which namespace, and which API operations |
| DiscoveryClient calling API | Which client, which endpoint resources, namespace scope |
| Use EndpointSlice | API group `discovery.k8s.io` and resource `endpointslices` when the chosen mechanism uses them |
| Add Configuration Watcher | Watcher ServiceAccount and separate permissions based on notification style |
| Add only HTTP health probes | Whether the probe itself actually calls the Kubernetes API from the application |

Spring Cloud Kubernetes documentation lists required resource permissions by dependency group; concrete permissions must still match the features actually enabled. Do not grant both Secret and discovery permissions just because the project includes a config starter. [Spring Cloud Kubernetes: Security Configurations Inside Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html).

## 10. Layered Troubleshooting

| Symptom | What to Check First | Remediation |
| --- | --- | --- |
| Pod fails to create due to missing ServiceAccount | Name and namespace, ReplicaSet events | Create the right ServiceAccount before the Pod |
| Error message mentions `...:default` | `serviceAccountName` on each Pod | Fix the Pod template and wait for rollout |
| API returns `401` | Credentials, token, expiration, audience | Fix authentication before opening permissions |
| API returns `403` | Identity, verb, resource, namespace in the error | Match the request against the Role and binding |
| Timeout or TLS error | Network path, DNS, CA, API endpoint | Fix connectivity or appropriate trust |
| Reads ConfigMap yet startup still fails | Import, source name, profile, required keys | Check Spring configuration and source data |
| Default ServiceAccount can also read | Bindings to `default` or groups | Remove unintended shared permission grants |
| Old Pods work, new Pods fail | Credentials and settings when creating new Pods | Compare template, mounts, and client |

Kubernetes performs authentication and authorization in separate steps; authorization denials must be distinguished from API server connectivity errors. [Kubernetes: Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/).

A typical error:

```text
User "system:serviceaccount:team-orders:orders-api"
cannot list resource "configmaps"
in API group ""
in the namespace "team-orders"
```

This message indicates the denied request is `list configmaps` by the expected identity. Adding only `get` or renaming the ConfigMap will not authorize that `list` request. Compare against the read mode the client actually runs.

Do not use `cluster-admin` as a temporary troubleshooting step for an application. If an error demands a permission, clarify why that permission is needed; if it falls outside the contract, consider disabling the feature that generated the request.

## 11. Practice Exercise and Completion Criteria

Execute in an isolated lab namespace:

1. Create the ServiceAccount, Role, RoleBinding, and ConfigMap as in section 4.
2. Build the Spring image, declare the Deployment, and wait for two replicas to become ready.
3. Record the name of each Pod and the ServiceAccount in use.
4. Run the eight permission checks; explain any result that differs from expectations.
5. Confirm each replica returns the ConfigMap marker.
6. Describe how to switch to file-based configuration when the application no longer needs the API.
7. Specify which identity will be used if Configuration Watcher is added later.

Acceptance table:

| Criterion | Required Evidence |
| --- | --- |
| Explicit identity | All target Pods use `orders-api` |
| Sufficient read permissions for lab | `get` and `list configmaps` allowed in `team-orders` |
| No out-of-contract permissions | Tests for `watch`, Secrets, writing config, and cross-namespace access are denied |
| No reliance on `default` | `default` has no permission to read the lab ConfigMap |
| Working application path | Each replica returns `orders-from-kubernetes-api` |
| Appropriate credentials | Pods needing the API receive tokens; no admin token packaged in the image |
| Separated responsibilities | Application, watcher, and pipeline have separate identity plans |

The design meets requirements when the ServiceAccount name in the manifest, the RBAC permissions, and the application's actual requests follow a single clear contract. A dedicated ServiceAccount is the starting point for limiting permissions; choosing fewer API features and verifying denied permissions is what preserves those limits as the system evolves.
