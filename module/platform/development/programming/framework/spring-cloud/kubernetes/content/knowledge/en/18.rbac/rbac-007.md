# Granting Secret Read Permissions Within the Necessary Scope

In the **RBAC Authorization** chapter of the **SPRING_CLOUD_KUBERNETES** module, Secret read permissions must be designed from the application's actual requirements. A Spring application needing a database password does not mean its ServiceAccount must be allowed to read every Secret in the namespace.

The goal of this lesson is to identify the right identity, data delivery path, API operations, and resource scope; then test both allowed cases and cases that must be denied. Spring configuration selecting a Secret source and Kubernetes policy allowing Secret reads are two separate layers.

## 1. Scenario and Target Outcomes

Suppose the `payments` namespace has the following Secrets:

| Secret | Purpose | Does `orders-service` Need It? |
| --- | --- | --- |
| `orders-db-auth` | Database account for the orders application | Yes |
| `orders-migration-auth` | Migration account with higher privileges | No |
| `payroll-db-auth` | Account belonging to another service | No |

These Secrets are provisioned through the lab environment's secret management workflow. There is no need to display or copy their values to learn RBAC.

There are two reasonable deployment outcomes:

- **Using mounted files:** the container receives only the required keys; the application's ServiceAccount has no permission to read Secrets via the Kubernetes API.
- **Application calling the API:** the application's identity can perform only the needed operations within the chosen scope. If the client performs named GETs, it can be restricted with `get` and `resourceNames`.

Do not treat "the application starts up" as the sole criterion. The practice must also prove the application cannot read the migration Secret, another service's Secret, or a Secret of the same name in another namespace.

## 2. Write Requirements as an Access Contract

Before creating a Role, fill in the following table for each component:

| Question | Example Answer |
| --- | --- |
| Who reads? | ServiceAccount `orders-api` in the `payments` namespace |
| How does it read? | Client sends a direct GET for a single Secret object |
| Which resource does it read? | `secrets` in the core API group |
| Where? | `payments` namespace |
| Which name? | `orders-db-auth` |
| Which operations are needed? | Only `get` at configuration load time |
| Does it need to watch changes? | Not yet; no `list` or `watch` needed |
| What evidence confirms it? | Permission checks and the client's actual API requests |

This table also helps distinguish the business application, Configuration Watcher, and deployment pipeline. They do not necessarily need the same permissions, even though all participate in a configuration update flow.

A ServiceAccount is identified by both its namespace and its name. The identity in the API example is:

```text
system:serviceaccount:payments:orders-api
```

`orders-api` in another namespace is a different identity. Setting `spring.application.name=orders-service` does not automatically select a ServiceAccount for the Pod either. See [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

## 3. Understand Secret Read Permissions Correctly

| Verb | Typical Request Type | Data Scope to Consider |
| --- | --- | --- |
| `get` | Read one Secret by name | Can receive the entire contents of that object |
| `list` | List a set of Secrets | Response can contain Secret data, not just names |
| `watch` | Watch events for a set of Secrets | Events can carry full changed object contents |

`list` is not a lightweight permission just to see which Secrets exist. Kubernetes recommends strictly limiting Secret read permissions, especially `list` and `watch`; see [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

At the HTTP level, the following two requests both use the GET method yet carry different authorization verbs:

```text
GET /api/v1/namespaces/payments/secrets/orders-db-auth
    -> RBAC verb: get

GET /api/v1/namespaces/payments/secrets
    -> RBAC verb: list
```

Do not infer RBAC verbs solely from the HTTP method. A library might use a collection GET to look up a Secret by name on the client side; in that case, `get` on the individual object is not enough.

### Object Scope Is Not Key-Level Scope

A rule allowing reads of `orders-db-auth` does not allow only `data.password`. Standard RBAC provides no mechanism to read one key of a Secret while hiding the remaining keys in the same object.

If the same Secret holds both an application account and a database admin account, adding `resourceNames` still lets the application read both. Data design must separate secret groups by consuming subject and their privileges.

Displaying only `metadata.name` in the CLI does not create field-level authorization either. `kubectl get secret ... -o name` only reduces terminal output; it does not alter the meaning of granted API permissions.

## 4. Minimal Role for a Client Actually Doing Named GETs

The example below is for a client confirmed to call GET directly on `orders-db-auth`. This is a narrowly scoped RBAC policy; it does not promise that every version of Spring Cloud Kubernetes Secrets PropertySource works with the same set of verbs.

Practice prerequisites: the `payments` namespace exists, and the deployer is allowed to manage the corresponding ServiceAccount, Role, and RoleBinding. Secrets are provisioned separately and no secret values appear in the RBAC manifests.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: payments
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-db-secret-get
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["orders-db-auth"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-api-db-secret-get
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: payments
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-db-secret-get
```

In the Deployment's Pod template, select the right identity:

```yaml
spec:
  template:
    spec:
      serviceAccountName: orders-api
```

An API-calling client needs an appropriate in-cluster authentication mechanism, typically the token issued to the ServiceAccount along with the cluster CA. Do not put an administrator token or personal kubeconfig inside the image to make the application bypass permission errors.

Meaning of key parts:

| Component | Role in Example |
| --- | --- |
| `apiGroups: [""]` | Secrets belong to the core API group |
| `resources: ["secrets"]` | Plural resource name used by the API |
| `resourceNames` | List of object names permitted to be read |
| `verbs: ["get"]` | Does not implicitly add list, watch, or modify permissions |
| `Role.metadata.namespace` | Where the resource resides and the rule takes effect |
| `RoleBinding.subjects` | Identity receiving the permissions |
| `Pod.spec.serviceAccountName` | Identity the workload actually uses |

`resourceNames` is a list of exact names, not a prefix expression. Do not write `orders-*` expecting it to match Secrets starting with `orders-`. Omitting `resourceNames` or supplying an empty list removes name restrictions. Roles, bindings, and name restrictions are described in [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### A Narrow Role Does Not Revoke Existing Broad Permissions

RBAC permissions are summed from active bindings; there is no `deny` rule to override another `allow` rule. If `orders-api` was already granted permission to read all Secrets earlier, adding the Role above does not shrink its aggregate permissions.

Therefore, an unexpected result in a denial check should prompt a search for old bindings, ServiceAccount group bindings, or related ClusterRoleBindings. Looking solely at the newest Role manifest is not enough to conclude the effective scope.

## 5. Compare with How Spring Cloud Kubernetes Actually Reads Secrets

Spring Cloud Kubernetes can inject Secrets into the Spring Environment via Secrets PropertySource. Reading Secrets via API is disabled by default; when enabled, permissions in Kubernetes must still be restricted. The documentation also presents the option of sharing secrets via volume mounts. See [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html).

### 5.1. Selecting a Source Name Is Not Equivalent to a Single-Object GET

A configuration selecting an API source can look like this, illustrated with properties from the 3.3 branch:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: false
      discovery:
        enabled: false
      secrets:
        enabled: true
        enable-api: true
        namespace: payments
        name: orders-db-auth
        include-profile-specific-sources: false
        fail-fast: true
```

This is **data selection configuration**, not proof that the application can read only a single Secret. Nor is it a complete configuration ready to pair immediately with the `get` Role from section 4.

At tag **Spring Cloud Kubernetes 3.3.3**, `KubernetesClientConfigUtils.secretsDataByName` retrieves data via a namespace-scoped cache before processing the name list. The cache calls `listNamespacedSecret` without a name filter in that call. Thus, on this execution path, a named GET permission does not satisfy the LIST request. You can inspect [KubernetesClientConfigUtils](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-client-config/src/main/java/org/springframework/cloud/kubernetes/client/config/KubernetesClientConfigUtils.java) and [KubernetesClientSecretsCache](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-client-config/src/main/java/org/springframework/cloud/kubernetes/client/config/KubernetesClientSecretsCache.java) directly.

The Fabric8 variant at the same tag also has a cache calling `client.secrets().inNamespace(namespace).list()`. Switching starters from one client to another does not automatically prove a narrower permission scope; see [Fabric8SecretsCache 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-config/src/main/java/org/springframework/cloud/kubernetes/fabric8/config/Fabric8SecretsCache.java).

This observation is specific to that version. With another release, check the exact library version, initialization path, caching mechanism, and actual requests; do not assume every release reads the same way.

### 5.2. Do Not Widen Permissions Just to Clear Startup Errors

If the security requirement is "the application may read only one Secret," yet the implementation requires listing the whole namespace, the design options are:

| Option | What Must Be Proven |
| --- | --- |
| Switch to volume mount and `configtree:` | Application reads the right files without needing the Secret API |
| Use a client/adapter performing named GETs | No background LIST, including during refresh and restarts |
| Choose a LIST/WATCH mechanism with a compatible field selector | All related requests preserve the name restriction |
| Accept namespace-scoped read permission dedicated to the app | Namespace contains only approved secrets; newly created Secrets there are also within the granted scope |

The last option changes the scope model and must be explicitly documented. Do not describe it as "reads only one Secret" if the account can still list other Secrets in the namespace.

`include-profile-specific-sources: false` avoids selecting additional profile-based sources in the example; it does not turn a LIST implementation into GET. `fail-fast: true` does not grant permissions either—it enforces strict handling of source-loading errors per the release's behavior. Properties are listed in [Common application properties 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html).

If required credentials fail to load, the application should not keep serving with arbitrary defaults. Combine configuration checks and readiness appropriate for the application; do not turn missing secrets into a silent error that only surfaces on the first transaction.

## 6. When Name-Restricted LIST or WATCH Is Needed

Add these verbs only when the requirement is established. In standard RBAC, `resourceNames` can restrict LIST/WATCH if the request sends a matching `metadata.name` field selector. RBAC does not fetch the whole collection and filter results by name list for the client.

Example alternative rule for a compatible client to observe exactly one Secret:

```yaml
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["orders-db-auth"]
    verbs: ["get", "list", "watch"]
```

With this rule, requests must have a matching form, for example:

```text
GET /api/v1/namespaces/payments/secrets?fieldSelector=metadata.name%3Dorders-db-auth

GET /api/v1/namespaces/payments/secrets?watch=true&fieldSelector=metadata.name%3Dorders-db-auth
```

This is a requirement on the request, not just a name setting inside the application. If the library creates an informer by LISTing the entire namespace and then filtering by name or label in memory, it remains incompatible with the rule above.

When testing via CLI, once the corresponding policy and identity-testing permissions are in place, you can observe with:

```powershell
kubectl -n payments get secrets --field-selector=metadata.name=orders-db-auth --watch -o name @identityArgs
```

The `identityArgs` variable is defined in the verification section below. Stop the watch with Ctrl+C after confirming. This command illustrates a client sending the selector; it does not prove your Spring client sends the same request.

If only a one-time GET at startup is needed, keep a simple `get` rule rather than adding WATCH "just in case." If multiple names are allowed, the client may need multiple per-name requests; an unrestricted LIST is not automatically permitted merely because every desired name appears in `resourceNames`.

### Labels and Annotations Are Not Secret Authorization Boundaries

For example, `labels: {app: orders-service}` can help a library or watcher locate the right source. However, standard RBAC does not let you write a rule meaning "only read Secrets carrying this label." An account with unrestricted LIST can still send a request without a label selector.

Do not confuse label selectors used for data processing with name constraints enforced by the API server during authorization. A filter the client can choose to omit is not a guarantee that the client cannot read other data.

## 7. Option Without Secret API for the App: Mount the Exact Data

When an application only needs credentials at startup, using volumes can satisfy the requirement without granting `get`, `list`, or `watch` on Secrets to its ServiceAccount.

This example is a **separate option** using ServiceAccount `orders-mounted`; do not bind any Secret-reading Role to this account. Secret `orders-db-auth` in the `payments` namespace has `username` and `password` keys already provisioned through the secret management channel.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-mounted
  namespace: payments
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-mounted
  namespace: payments
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-mounted
  template:
    metadata:
      labels:
        app: orders-mounted
    spec:
      serviceAccountName: orders-mounted
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.com/training/orders-service:1.0.0
          volumeMounts:
            - name: db-auth
              mountPath: /run/secrets/orders
              readOnly: true
      volumes:
        - name: db-auth
          secret:
            secretName: orders-db-auth
            items:
              - key: username
                path: spring.datasource.username
              - key: password
                path: spring.datasource.password
```

Replace the illustrative image with your lab environment's application image. Packaged configuration in this variant:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configtree:/run/secrets/orders/"
  cloud:
    kubernetes:
      config:
        enabled: false
      discovery:
        enabled: false
      secrets:
        enabled: false
        enable-api: false
```

Here Spring Boot loads the configuration tree directly. The two filenames become properties `spring.datasource.username` and `spring.datasource.password`; there is no need to enable Secrets PropertySource to read the same data a second time. Remaining database connection configuration and driver belong to the application's own configuration. See [Externalized Configuration — configuration trees](https://docs.spring.io/spring-boot/reference/features/external-config.html).

Kubelet provisions the Secret volume to the Pod via the platform mechanism; the application process's ServiceAccount needs no Secret GET permission just to read mounted files. Conversely, `automountServiceAccountToken: false` only disables automatic mounting of ServiceAccount API credentials—it does not revoke existing RoleBindings and does not block mounting declared Secret volumes. See [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

In a multi-container Pod, mount the volume only in the container that needs it. `items` limits which keys appear in that volume; it is not key-level API authorization. Additionally protect filesystem permissions via image UID/GID, workload modification rights, and container access rights.

The variant above disables discovery because the application does not use the Kubernetes API. If DiscoveryClient via API is still actually needed, configure the appropriate identity and discovery permissions; that still does not require granting Secret read permissions. Spring Cloud LoadBalancer does not create a need to read another service's credentials either.

Synchronized Secret files do not mean connection pools or Spring beans have picked up new credentials. In the startup-read example, use a rollout workflow on rotation if a safe reload mechanism has not been designed.

## 8. Namespace Restrictions and Cross-Namespace Access

A RoleBinding grants permissions for namespaced resources in the namespace containing the binding. If you need to read a Secret in another namespace, place the Role and RoleBinding in the **namespace containing the Secret**, and reference the right ServiceAccount from the source namespace.

Optional example: `orders-api` in `payments` needs to GET `partner-api-auth` in `shared-config`. Both namespaces exist and this permission has been verified as necessary:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: partner-secret-get
  namespace: shared-config
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["partner-api-auth"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-api-partner-secret-get
  namespace: shared-config
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: payments
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: partner-secret-get
```

The two namespaces in the example have different meanings: `metadata.namespace: shared-config` defines where permissions are granted on resources; `subjects[].namespace: payments` identifies the recipient identity. The client must also actively send requests to the `shared-config` namespace.

A RoleBinding in `payments` does not cause a similarly named Role in `shared-config` to be referenced automatically. With `roleRef.kind: Role`, the referenced Role resides in the same namespace as the RoleBinding.

You can define a ClusterRole to reuse rules and then bind it with RoleBindings in selected namespaces. Conversely, a ClusterRoleBinding expands namespaced permissions across the entire cluster. Even with `resourceNames`, identical Secret names in multiple namespaces are different objects; do not use a ClusterRoleBinding to save a few manifests and accidentally grant permissions everywhere.

Cross-namespace API permissions do not allow `volumes[].secret.secretName` to directly mount a Secret from another namespace. With volume mounts, the referenced Secret must reside in the same namespace as the Pod. If the platform synchronizes secrets into the application's namespace, the sync controller must have its own identity and permission scope.

## 9. Verify Both Granted Permissions and Required Denials

The commands below are instructions for running in a lab cluster, not proof that a specific cluster has already been tested. The runner needs permission to impersonate the identity and groups used. If the cluster restricts this, ask an operator to test with the workload identity via an approved mechanism; do not hand an admin token to the application.

### 9.1. Create Identity Check Parameters in PowerShell

Example for the API account from section 4:

```powershell
$principal = 'system:serviceaccount:payments:orders-api'
$identityArgs = @(
    "--as=$principal"
    '--as-group=system:authenticated'
    '--as-group=system:serviceaccounts'
    '--as-group=system:serviceaccounts:payments'
)
```

Groups are included to catch permissions granted via ServiceAccount group bindings. Group impersonation also requires permission. If the impersonation step or authorization query is denied, that is not yet a conclusion about the application's Secret read permissions.

### 9.2. Verify the Matrix for the Named-GET Option

With only the policy in section 4 and no widening bindings, the expected results are:

| Request | Expected Result |
| --- | --- |
| GET `payments/orders-db-auth` | `yes` |
| GET `payments/orders-migration-auth` | `no` |
| GET `payments/payroll-db-auth` | `no` |
| LIST Secrets in `payments` | `no` |
| WATCH Secrets in `payments` | `no` |
| PATCH `payments/orders-db-auth` | `no` |
| GET `analytics/orders-db-auth` | `no` |
| CREATE Pod in `payments` | `no` for an account that only reads this source |

Corresponding commands:

```powershell
kubectl auth can-i get secrets/orders-db-auth -n payments @identityArgs
kubectl auth can-i get secrets/orders-migration-auth -n payments @identityArgs
kubectl auth can-i get secrets/payroll-db-auth -n payments @identityArgs
kubectl auth can-i list secrets -n payments @identityArgs
kubectl auth can-i watch secrets -n payments @identityArgs
kubectl auth can-i patch secrets/orders-db-auth -n payments @identityArgs
kubectl auth can-i get secrets/orders-db-auth -n analytics @identityArgs
kubectl auth can-i create pods -n payments @identityArgs
```

If you intentionally added name-restricted LIST/WATCH in section 6 or cross-namespace permissions in section 8, build a separate matrix for those changes. Unrestricted LIST should still not be allowed merely because conditional name-restricted LIST exists.

`kubectl auth can-i` evaluates whether the described request would be authorized; it does not confirm the Secret exists, its data is right, or Pod networking works. See [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

### 9.3. Confirm Real Requests Without Printing Secret Values

After permission checks, try GETting the permitted object, printing only the name:

```powershell
kubectl -n payments get secret orders-db-auth -o name @identityArgs
```

Expected output when the object exists:

```text
secret/orders-db-auth
```

Try an unpermitted object:

```powershell
kubectl -n payments get secret orders-migration-auth -o name @identityArgs
```

Expected outcome is `Forbidden`. There is no need to use `-o yaml`, `-o json`, or decode `data` to verify RBAC. If GET is authorized yet returns `NotFound`, check the name/namespace and Secret provisioning workflow rather than widening the Role.

Next, run the actual application under the Pod's identity and inspect sanitized error logs or audit metadata. The CLI may succeed with GET while Spring fails on LIST; that exact difference shows you need to check the library's API call path.

Check the ServiceAccount on both the template and the actual Pod, replacing `POD_NAME` with the appropriate name:

```powershell
kubectl -n payments get deployment orders-service -o jsonpath='{.spec.template.spec.serviceAccountName}'
kubectl -n payments get pod POD_NAME -o jsonpath='{.spec.serviceAccountName}'
```

Editing the template does not change an old Pod's ServiceAccount in place; new Pods from the corresponding rollout are needed. Do not just check the account name in the intended manifest and ignore the running workload.

### 9.4. Investigate Unexpectedly Broad Permissions

If a negative check returns `yes`, someone with administrative rights over the relevant scope must inspect:

- RoleBindings granted directly to the ServiceAccount.
- Bindings to the `system:serviceaccounts:payments` group, all-ServiceAccounts group, or broader groups.
- ClusterRoleBindings and associated ClusterRoles.
- Indirect permissions via the ability to create/modify workloads or access containers.

Do not grant `edit`, `admin`, or `cluster-admin` just to fix a Secret read error. A self-styled "read-only" Role can still read all secrets if its rule permits unrestricted LIST on Secrets.

## 10. Separate Permissions of the Application and Configuration Watcher

Configuration updates can involve multiple distinct subjects:

```mermaid
flowchart LR
    P["Pipeline or secret provisioning system"] --> S["Secret is updated"]
    S --> K["Kubelet syncs volume"]
    K --> A["Application reads file"]
    S --> W["Configuration Watcher observes API"]
    W --> R["Refresh notification to application"]
```

In this architecture, a file-reading application may need no Secret API access, whereas the Watcher needs source observation permissions. They must have separate ServiceAccounts and separate permission reviews.

| Component | Scope to Review |
| --- | --- |
| Volume-reading application | Mounted files/keys, container receiving volume, filesystem permissions |
| Application actively GETting Secret | Secret name, namespace, re-read capability when needed |
| Configuration Watcher | Watched namespaces, actual LIST/WATCH, discovery of target resources |
| Secret provisioning or rotation system | Secret source write permissions and credential handoff workflow |
| Deployment pipeline | Workload modification rights; do not share with the application by default |

Configuration Watcher can notify via HTTP or Spring Cloud Bus; label and watched-source configuration depend on the release. Do not assume only labeled Secrets fall within the Watcher account's readability. Cross-check watcher requests against effective RBAC. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

For informers, inspect both initial list requests and watch, reconnect, and resync behavior. A manual GET test succeeding does not guarantee the entire watcher lifecycle will work.

HTTP permission to call `/actuator/refresh` also depends on endpoint security mechanisms and network connectivity. A RoleBinding for Secrets does not grant that HTTP permission. Similarly, DiscoveryClient needs read permissions for the corresponding discovery resources, not Secret read permissions by default; Spring Cloud LoadBalancer is not a reason to merge Secrets into a general read Role.

## 11. Limit Indirect Access Paths and Protect Data After Reading

### 11.1. Workload Modification Rights Can Bypass Direct GET Checks

An identity barred from GETting Secrets yet permitted to create Pods referencing a Secret can access that data through the workload. Permissions to modify Deployments to add volumes, swap images, run sidecars, or pick a more privileged ServiceAccount must also be controlled per platform policy.

Therefore, the Secret matrix is necessary but does not represent the entire security boundary. Also evaluate workload create/modify rights, `pods/exec`, debug containers, and pipeline account permissions. Kubernetes outlines these risks in [RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

Do not merge the migration account, application account, and watcher account just to reduce the number of ServiceAccounts. They have different data needs and lifecycles; separating identities makes permission scope and revocation clearer.

### 11.2. Revoking Permissions Does Not Erase Already-Read Data

Removing a RoleBinding can block subsequent API requests under remaining policies, yet it does not clear passwords from application memory, unmount volumes automatically, or close already-authenticated database connections.

When credential usage must be revoked, coordinate with the target system to rotate or invalidate the credential, handle Pods/clients still holding old data, and check all related bindings. Do not treat `can-i no` as proof that the credential has expired at the database.

If Secrets are version-named, such as `orders-db-auth-r2`, update both data references and the name allowlist per your deployment workflow. During a transition window you may need to allow both old and new names; after convergence, remove the old name. Never drop `resourceNames` completely just to avoid managing rotation.

### 11.3. Audit Using Metadata Without Copying Secret Payloads

To verify scope, the details usually needed are calling identity, verb, namespace, resource name, URI/selector, and response code. Audit policies should avoid logging request/response bodies containing Secrets.

Example rule for administrators to integrate into an existing audit policy, placed before broader rules that could match the same request:

```yaml
rules:
  - level: Metadata
    resources:
      - group: ""
        resources: ["secrets"]
```

This is an illustrative rule, not a complete cluster audit policy. Rule ordering and audit levels must be reviewed in the overall policy; see [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

On the application side, do not log the ServiceAccount token, decoded Secret data, or credential values during property binding. Spring endpoint sanitization and exposure limits still need to be configured; base64 in `data` fields is not security encryption. Narrowly scoped read permissions cannot prevent an application from leaking secrets it has already received.

## 12. Diagnose by Error Type

| Symptom | Cause to Verify | Remediation |
| --- | --- | --- |
| `Unauthorized` when calling API | Token, audience, expiration, or authentication mechanism | Fix authentication; do not add verbs to fix token errors |
| `Forbidden` on `get` verb | Wrong identity, namespace, Secret name, or missing binding | Cross-check access contract and actual Pod |
| CLI GET works yet Spring reports `cannot list secrets` | Client uses LIST path | Check release/implementation; choose appropriate data delivery mechanism |
| Named LIST/WATCH still denied | Request lacks right field selector or unrestricted background LIST remains | Inspect actual requests; do not drop allowlist reflexively |
| `can-i yes` yet GET returns `NotFound` | Wrong name/namespace or Secret not provisioned yet | Fix provisioning source and reference |
| Pod mount fails yet API Role is right | Mounted Secret/key missing, wrong namespace, or platform error | Check mount events; app API permissions do not fix volume errors |
| App reads Secret outside list | Another binding grants extra permissions | Audit aggregate permissions then narrow the right binding |
| Volume updates yet connections still use old credential | Client/pool retains startup value | Execute designed update or rollout mechanism |

## 13. Completion Evidence for a Secret Read Policy

A configuration is ready for handoff when it has all of the following evidence:

1. ServiceAccount verified on running Pods, not only on the planned template.
2. Data delivery path documented: named API, conditional LIST/WATCH, or volume/configtree.
3. Positive checks for the required source and negative checks for out-of-scope names, namespaces, and verbs.
4. Client behavior verified on the exact release, including startup and reloads if used.
5. Workload rights and other bindings that could widen access are controlled.
6. Rotation/revocation workflow and error observation without printing secret contents are in place.

In this lesson's scenario, if `orders-service` only needs credentials at startup, mounting the exact keys into the right container is a direct option to avoid Secret API access for the application. When API access is genuinely needed, permissions must match the requests the client sends; the goal is clearly scoped effective access verified by both allowed and denied results.
