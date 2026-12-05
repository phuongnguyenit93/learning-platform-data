# Principle of Least Privilege for Secrets

In the **Integration Security** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you on determining exactly who needs to receive a Secret, how they receive it, and which permissions are required. The goal is for the Spring application to use the necessary credentials without a bug in the application escalating into permission to read every Secret in the namespace or cluster.

Decisions regarding DiscoveryClient, ConfigMap, Spring Cloud LoadBalancer, and Configuration Watcher must each be examined separately. An application needing a service's address does not automatically create a need to read Secrets; needing configuration updates does not automatically create a need to watch all Secrets.

## 1. Scenario and Lesson Objectives

Suppose the `orders` service runs in the `payments` namespace and needs to connect to a database using credentials in the Secret `orders-db-runtime`. The Secret has two keys: `username` and `password`. A migration task uses a more privileged account stored in a separate Secret `orders-db-migrator`.

Requirements for the request-serving process:

- Receive the runtime credentials needed to access the database.
- Do not receive migration credentials or credentials of other services.
- Do not create, modify, or delete Secrets.
- Must not modify workloads or RBAC to expand access.
- Update credentials via a verifiable process without logging their values.

Examples in this lesson assume the test namespace and Secret have been provisioned through the environment's secret management process. Manifests do not contain real credential values. When deploying, replace the illustrative image with your prepared application image.

After this lesson, you will be able to choose between Secret volumes and API reads, write a Role for a GET-by-name contract, identify indirect permissions, and verify both required permissions and out-of-scope permissions.

## 2. Determine the Data Path Before Writing RBAC

There are two very different paths for receiving a Secret:

```text
Path A: Kubernetes API → kubelet → Secret volume → Spring process
Path B: Spring process + ServiceAccount credential → Kubernetes API → Secret
```

In Path A, kubelet provides the volume to the Pod via Kubernetes' mechanism. The application's ServiceAccount does not need `get secrets` permission just for the application to read mounted files. However, the process with file read permission still receives the secret values; lacking API permission does not mean being unaware of the Secret. [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

In Path B, the application is a client of the API server. You must verify the exact identity, namespace, resource, name, and verb the client actually invokes.

| Delivery Method | Does the Application Need API Secret Read Permission? | Data Scope to Control |
| --- | --- | --- |
| Volume referencing a Secret | No, if only reading mounted files | Referenced Secret, projected keys, and mounted containers |
| `secretKeyRef` for environment variables | No, if only receiving Kubernetes-injected variables | Each declared key; process update lifecycle |
| Client GET Secret by name | Yes | The entire object fetched by GET, even if code only uses one key |
| Client LIST/WATCH Secret | Yes | Actual set of objects the request is permitted to return |
| Controller syncing Secrets from external systems | Permissions belong to each component in the chain | Controller/provider identity, external source, and Kubernetes target |

Kubernetes warns that LIST/WATCH Secret permissions can expose Secret contents, and anyone allowed to create Pods can reference Secrets in the namespace. Thus, "list-only" and "no direct GET" are not by themselves proof of isolation. [Kubernetes: Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

### Three Permission Scopes to Design Together

1. **Data retrieval permission:** Which ServiceAccount or component can retrieve the Secret from the API/external source?
2. **Data reception permission:** Which Pods, containers, and processes receive the files or environment variables?
3. **Credential usage permission:** What can the account inside the Secret do at the target database or service?

A very narrow ServiceAccount still cannot compensate for a Secret holding a database administrator account. Conversely, a database account with narrow runtime privileges is no reason to grant the application permission to read Secrets of other services.

## 3. Express Least Privilege as a Concrete Contract

Do not start with a generic Role "for every Spring application." Start with a verifiable contract:

| Restriction Dimension | Decision for the `orders` Example |
| --- | --- |
| Identity | Dedicated ServiceAccount for the runtime workload |
| Namespace | Only `payments` |
| Resource | Only `secrets` when the API path truly needs it |
| Object name | Only `orders-db-runtime` in the GET option |
| Verb | GET; do not default to adding LIST/WATCH or write permissions |
| Receiving container | Application container needing the database connection |
| Received data | Runtime credentials; migration credentials live in a separate Secret |
| Usage lifetime | Rotation and revocation mechanisms exist at the target system |

Kubernetes RBAC adds permissions from all relevant bindings and has no deny rules. A Role with narrow `resourceNames` does not nullify broad permissions granted by another RoleBinding or ClusterRoleBinding. A Role is namespace-scoped; a RoleBinding referencing a ClusterRole still grants namespaced permissions within the binding's namespace. [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Consequently, checks must rely on the **effective permissions of the identity**, not just the newly written manifest. Review direct bindings, bindings to ServiceAccount groups, and permissions inherited via groups granted in the environment.

### Secret Is the Object Unit, Not an RBAC Key Unit

GET permission on a Secret allows reading that object's data. The fact that code only accesses `data.password` does not restrict someone holding the same API credential to reading only the `password` key.

If two recipients must not see the same data, split them into separate Secrets with appropriate lifecycles and permissions. For instance, keep `orders-db-runtime` and `orders-db-migrator` separate rather than placing both runtime and admin passwords in one object and relying on code to ignore the stronger key.

When projecting volumes, `items` limits which keys appear in that volume. That is a restriction on the file-delivery path, not per-key GET permission, and does not replace controlling who can modify the Pod.

## 4. Option A: Receive Secret via Volume, Without Secret API Permissions

This option fits when the application only needs to receive credentials from files. In the baseline example, the application calls other services via Service DNS and does not need to use the Kubernetes API directly for discovery or configuration.

### 4.1. Dedicated ServiceAccount and Narrowly Projected Volume

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-runtime
  namespace: payments
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: payments
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      serviceAccountName: orders-runtime
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 2000
        fsGroup: 2000
      containers:
        - name: app
          image: registry.example.internal/orders:1.0.0
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: database-credentials
              mountPath: /etc/app-secrets
              readOnly: true
      volumes:
        - name: database-credentials
          secret:
            secretName: orders-db-runtime
            defaultMode: 0440
            items:
              - key: username
                path: db.username
              - key: password
                path: db.password
```

There is no Role or RoleBinding granting Secret read permission to `orders-runtime` in this option. That still must be verified against existing cluster bindings.

Only containers with the corresponding `volumeMounts` receive that mount path. If adding sidecars or init containers, review each container's need to receive credentials. `readOnly: true` restricts writes to the mount; it does not stop the process from reading and exfiltrating the data.

`0440` is YAML octal notation, corresponding to `288` if written as a decimal integer in JSON. The image must be able to run under the chosen UID/GID; verify file read permissions after applying the group to the volume. Do not switch to world-readable permissions just as a quick fix for a file permission error. [Kubernetes: Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

Disabling automount removes one unnecessary API credential injection path. This setting does not revoke existing RBAC permissions, does not remove manually mounted tokens, and does not block external identity mechanisms if the Pod uses them. [Kubernetes: Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

### 4.2. Loading Files Using Spring Boot Configuration Trees

Application configuration for the baseline option:

```yaml
spring:
  application:
    name: orders
  config:
    import: "configtree:/etc/app-secrets/"
  cloud:
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: false
      secrets:
        enabled: false
```

The two files `db.username` and `db.password` produce the corresponding properties `db.username` and `db.password`. Spring Boot supports `configtree:` to load files as configuration values; dotted filenames map to property names. The example omits the `optional:` prefix because credentials are required inputs. [Spring Boot: Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

There is no `spring.config.import: "kubernetes:"` in this option. Disabling Spring Cloud Kubernetes' Secret property source does not stop Spring Boot from reading the volume with `configtree:`; those are two separate configuration paths.

Marking the config directory as required does not replace validating individual properties. The application must still verify that required values exist and are valid before serving traffic, while avoiding default passwords when configuration is missing.

Enable/disable flags must be placed in the configuration phase that actually takes effect. The example above assumes Spring Boot's Config Data mechanism; if a project uses legacy bootstrap, check the configuration location for the corresponding release. [Spring Cloud Kubernetes: Kubernetes Ecosystem Awareness](https://docs.spring.io/spring-cloud-kubernetes/reference/kubernetes-awareness.html).

### 4.3. If DiscoveryClient Is Still Needed

An application can receive Secrets via volumes while still needing a token and API permissions for discovery. In that case, adjust ServiceAccount/token settings and grant permissions strictly to the discovery resources used by the release, such as Services along with Endpoints or EndpointSlices; do not add `secrets` to that Role automatically.

Similarly, reading only ConfigMaps does not imply reading Secrets. Spring Cloud LoadBalancer selects service instances; that functionality is not a reason to grant credential read permissions. The goal here is separating feature requirements from Secret permissions, not forcing every application to disable discovery.

## 5. Option B: Client Truly Only GETs One Secret by Name

Some applications need to read Secrets via the Kubernetes API. Before granting permissions, verify client behavior through documentation, configuration, and actual requests for the exact version. In the option below, the selected contract is:

```http
GET /api/v1/namespaces/payments/secrets/orders-db-runtime
```

The client does not need to find Secrets by label, list the namespace, or open an informer for Secrets. The RBAC template below expresses that exact GET contract; it does not guarantee every Spring Cloud Kubernetes starter issues only that single request.

### 5.1. Role and RoleBinding for a Single Object

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api-reader
  namespace: payments
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-db-read-one
  namespace: payments
rules:
  - apiGroups:
      - ""
    resources:
      - secrets
    resourceNames:
      - orders-db-runtime
    verbs:
      - get
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-db-read-one
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: orders-api-reader
    namespace: payments
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-db-read-one
```

`apiGroups: [""]` denotes the core API group, where Secrets reside. `resourceNames` contains object names, not key names inside `data`, not labels, and not file paths.

A Pod using Option B must specify `serviceAccountName: orders-api-reader` and receive suitable API credentials, such as a Kubernetes-issued ServiceAccount projected token. Do not copy Option A's disabled automount configuration onto a client expecting an automatic token and then work around errors with an admin token embedded in the image.

There are no `list`, `watch`, `create`, `update`, `patch`, or `delete` permissions in this Role. If another binding grants those permissions to the identity, effective permissions remain broader than this manifest suggests.

### 5.2. Relationship to Spring Cloud Kubernetes Property Source

To select a Secret by name, source-identifying properties typically take the form:

```yaml
spring:
  cloud:
    kubernetes:
      secrets:
        name: orders-db-runtime
        namespace: payments
        include-profile-specific-sources: false
```

This is a **source-selection snippet**, not complete configuration to enable API reading. You must select the proper starter/client, import/bootstrap mechanism, and feature-enable flags according to the project's BOM. Some release lines include an `enable-api` flag; do not treat that flag name or its default behavior as guaranteed across every release. [Spring Cloud Kubernetes: Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html), [Common application properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

Disabling profile-specific sources in the example prevents the contract from accidentally requesting an additional profile-derived Secret name. Also check `sources`, labels, extra namespaces, and configuration loaded from other locations; a local config snippet does not describe the full effective configuration.

If the application still issues LIST despite configuring a name, preserve the error details to pinpoint the cause: read strategy, cache, informer, source configuration, or another component. Do not add LIST/WATCH out of habit just so the application starts. Options to weigh are using a genuinely supported read-by-name mode, switching to volumes, or accepting a broader permission scope after clearly stating the need and limits.

## 6. LIST, WATCH, Label Selectors, and Name Restrictions

### 6.1. LIST/WATCH Are Data-Retrieval Permissions

GET by name targets a single object. LIST can return a set of objects along with their data; WATCH can stream object changes in an event stream. `kubectl get secrets` printing only names and types does not turn LIST into a metadata-only permission.

When the runtime only needs `orders-db-runtime`, granting access to list every Secret in `payments` opens an unnecessary data scope. If a watcher uses a separate identity, the ability to read that set of Secrets belongs to the watcher; it does not disappear simply because the application itself does not call the API directly.

### 6.2. Label Selectors Are Not a Kubernetes RBAC Boundary

A client can send `labelSelector=app=orders` to filter data. If the client's credential has permission to LIST Secrets across the namespace, another client using the same credential can send a request without that selector. A design stating "my application always filters by label" is application behavior, not label-based RBAC authorization.

Labels remain useful for coordinating or selecting objects for a controller, but keep two questions separate: what the controller intends to process and what the controller's identity is allowed to read.

### 6.3. LIST/WATCH with `resourceNames` Is Conditional

Kubernetes can combine name restrictions with LIST/WATCH, but the client's request must include a matching `metadata.name` field selector. A label selector does not satisfy this requirement. If the client uses an informer to LIST the entire namespace and then filters in memory, a name-restricted Role will not make that broad request succeed. [Kubernetes RBAC: referring to resources](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#referring-to-resources).

Therefore, only add name-restricted LIST/WATCH after proving the client sends the matching requests, including initial LIST, WATCH, and resynchronizations. Do not extrapolate from a manual test request succeeding to concluding the full informer lifecycle will succeed.

Name restrictions are also not a generic constraint for all verbs. For example, `resourceNames` cannot turn a top-level object creation permission into permission to create only a Secret with a fixed name. Provisioning and rotation tasks need separate permission designs rather than granting create permissions to the runtime process.

## 7. Separating Configuration Watcher from Application Identity

Configuration Watcher is a workload with its own permission needs. According to Spring Cloud Kubernetes documentation, Secret watching is not enabled by default; when enabled, selectors identify which Secrets the watcher intends to handle. Watcher can send refresh notifications via HTTP or Spring Cloud Bus. [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

For the `orders` scenario, you can choose one of the following designs:

| Update Design | Permission and Operational Needs |
| --- | --- |
| Secret volume and controlled rollout | App needs no Secret API access; deployment process is responsible for updating processes |
| App reads the exact Secret itself | Runtime identity needs proven necessary API permissions |
| Watcher detects changes and sends refresh | Watcher has its own ServiceAccount; inspect Secret scope and target endpoints |
| Secret source outside Kubernetes | Inspect workload/provider permissions, TTL, and revocation capabilities at the external source |

Do not use the watcher's ServiceAccount as the default ServiceAccount for all applications. If a controller needs broader permissions than the runtime, separating identities keeps that scope concentrated and easier to audit.

Restrict namespaces and object scope according to the implementation's actual capabilities. Selectors in watcher configuration do not automatically convert a broad LIST permission into label-restricted authorization. If requests cannot be narrowed by name, document the read scope the controller holds and consider separating controllers/namespaces by trust domain.

When refreshing via HTTP, protect the management endpoint with appropriate authentication, authorization, and network controls. When using Bus, review broker access rights, recipient sets, and the risk of receiving unintended events. Orchestration events do not need to carry Secret values; each notified component must still have a properly scoped path to retrieve data.

## 8. Controlling Indirect Access Paths

Checking only `get secrets` misses many ways data can be reached:

| Granted Capability | Impact to Evaluate |
| --- | --- |
| Create Pods or Pod-managing workloads | Can inject Secret references into a new Pod |
| Modify Deployments or Pod templates | Can change images, add mounts, or alter commands to extract data |
| Exec/attach into containers | Can access files, environment variables, or application state |
| Read logs or diagnostic artifacts | Can reveal credentials if the app logged or dumped them |
| Modify RBAC or impersonate stronger identities | Can escalate access for itself or workloads |
| Node access or privileged containers | Can bypass many workload-layer restrictions |

Kubernetes emphasizes that permission to create workloads can open access to mounted Secrets in the namespace; boundaries within the same namespace require careful scrutiny. Therefore, separating namespaces by trust domain and controlling workload creation/modification permissions is part of Secret design. [Kubernetes: RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

In this example, the runtime does not need to modify Deployments, create Pods, or edit RoleBindings. Deployment identities and Secret-provisioning identities are separate subjects; their permissions must also be limited to the work they genuinely perform.

If an organization wants someone to be able to update an image without changing which Secret the workload references, a single Deployment PATCH permission usually cannot express that boundary alone. Add admission policies or controlled deployment workflows for sensitive fields. This is a design consequence of controlling the Pod template, not a per-field deny capability in standard RBAC.

Do not treat NetworkPolicy, TLS, or etcd encryption as substitutes for read permissions. They address different boundaries. Encryption at rest must be configured with proper key management; it does not stop a client already authorized by the API server from reading a Secret. [Kubernetes: Encrypting Confidential Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/).

## 9. Protecting Data After It Is Loaded into Spring

Least privilege does not end when a GET request succeeds or a file is mounted. Credentials can continue appearing in the Spring Environment, configuration beans, connection pools, logs, exceptions, or heap dumps.

Good practices for `orders`:

- Do not log configuration objects holding passwords; avoid auto-generated `toString()` methods exposing sensitive fields.
- Do not return configuration values via helper endpoints or error responses.
- Do not place credentials on the Java command line, inside images, or in shared manifests.
- Pass only needed keys into the process; avoid importing an entire Secret via `envFrom` when only two keys are needed.
- Restrict recipients of logs, dumps, and diagnostic artifacts according to actual support needs.
- Monitor configuration loading and connection status using data free of secret values.

Base64 is only a representation encoding and provides no confidentiality. Committing Base64-encoded `data` fields or plaintext `stringData` still exposes credentials to anyone reading the repository. [Kubernetes: Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

Illustrative Actuator configuration for an application that only needs to expose health over HTTP:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
```

`show-values: never` keeps values masked for the corresponding endpoints; the exposure list restricts which HTTP endpoints are exposed. Also inspect JMX channels, custom endpoints, and the application's own authentication/authorization mechanisms. Masking values does not replace endpoint access control. [Spring Boot: Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

In the volume option, the application can map `db.username` and `db.password` to the appropriate datasource configuration without supplying default values. If a configuration bean validates completeness, error messages should state only the missing property name, never including received values in exceptions.

## 10. Verifying Effective Permissions Without Printing Secrets

### 10.1. Preconditions of the Check

The commands below use impersonation to test the application's identity. The runner must have permission to impersonate the user and corresponding groups. Examples simulate standard ServiceAccount groups; cross-check with your cluster's actual identity setup when interpreting results.

`kubectl auth can-i` queries the authorization system about an action without outputting Secret contents. An allowed result does not prove the object exists, that the credential is still valid at the database, or that the application actually sends the same request type. [Kubernetes: kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

### 10.2. GET Option: Check Both Required and Out-of-Scope Permissions

PowerShell example:

```powershell
$identityArgs = @(
    '--as=system:serviceaccount:payments:orders-api-reader'
    '--as-group=system:serviceaccounts'
    '--as-group=system:serviceaccounts:payments'
    '--as-group=system:authenticated'
)

kubectl auth can-i get secrets/orders-db-runtime -n payments @identityArgs
kubectl auth can-i get secrets/orders-db-migrator -n payments @identityArgs
kubectl auth can-i list secrets -n payments @identityArgs
kubectl auth can-i watch secrets -n payments @identityArgs
kubectl auth can-i patch secrets/orders-db-runtime -n payments @identityArgs
kubectl auth can-i get secrets/orders-db-runtime -n another-team @identityArgs
kubectl auth can-i create pods -n payments @identityArgs
kubectl auth can-i patch deployments.apps -n payments @identityArgs
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n payments @identityArgs
```

When only the permissions matching the lesson's GET contract exist, the expected results are:

| Action | Expected Result |
| --- | --- |
| GET `payments/orders-db-runtime` | `yes` |
| GET `payments/orders-db-migrator` | `no` |
| LIST/WATCH namespace Secrets | `no` |
| PATCH runtime Secret | `no` |
| GET Secret in `another-team` | `no` |
| Create Pods, patch Deployments, create RoleBindings | `no` |

The `no` answers here are intentional test outcomes, typically accompanied by a non-zero exit code from the command. Do not treat every non-zero exit code as a test-environment error.

If an out-of-scope action returns `yes`, inspect which bindings are granting extra permissions. A single narrow Role's name does not explain the identity's full permissions. Authorized operators can inspect metadata and rules of Roles/RoleBindings/ClusterRoleBindings without printing Secret data.

### 10.3. Volume Option: Denied API GET Can Still Be the Right Result

```powershell
$mountIdentityArgs = @(
    '--as=system:serviceaccount:payments:orders-runtime'
    '--as-group=system:serviceaccounts'
    '--as-group=system:serviceaccounts:payments'
    '--as-group=system:authenticated'
)

kubectl auth can-i get secrets/orders-db-runtime -n payments @mountIdentityArgs
kubectl auth can-i list secrets -n payments @mountIdentityArgs
```

The expected result for both commands is `no` in the model without Secret API permissions. Then verify separately that the container still loads the required properties from the volume and performs a valid database operation with runtime privileges.

Do not use `kubectl get secret -o yaml`, `printenv`, `cat` on password files, or endpoints returning credentials as default verification steps. Functionality can be proven via complete configuration status and connection success, while permission boundaries are proven via denied actions.

`can-i` tests the API authorization layer; it does not prove file read permissions, per-field admission constraints, or visibility of data already in memory. Those boundaries must be verified at their respective layers.

### 10.4. Reconciling Audit Logs with Actual Client Behavior

When you have access to cluster audit logs, search by ServiceAccount identity, verb, namespace, resource, and object name. If the client should GET one name yet audit logs show LIST across many Secrets, that is a critical mismatch between contract and implementation.

For Secrets, the `Metadata` audit level records operation metadata without recording request/response bodies. Administrators must place this rule before any broader rule that might log bodies, because policy rule order matters. [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

Example rule snippet to integrate into a managed audit policy:

```yaml
- level: Metadata
  namespaces:
    - payments
  resources:
    - group: ""
      resources:
        - secrets
```

This is a single entry in the `rules` list, not the complete configuration to enable API server auditing. Audit capture also depends on the operating environment's configuration and capabilities.

With volumes, the application reading files does not generate a new Secret API request per credential usage. Thus, the API audit log is not a log of every file read or every database query. When investigating, align the right data layers instead of concluding "the app made no GET request so the app does not know the Secret."

## 11. Rotation and Revocation: Small Permissions Must Pair with Short Lifetimes

Distinguish three events:

1. The Secret value in Kubernetes changed.
2. The application loaded and started using the new credential.
3. The old credential was revoked at the target system.

These three events do not happen simultaneously just because a Secret update command succeeded.

Kubernetes can update Secret volume data through its sync mechanism; mounts using `subPath` do not receive automatic updates that way. Values injected into environment variables of running containers also do not automatically change when a Secret is edited. [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/), [Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

Even when files have changed, a bean or connection pool may still hold the old credential. Choose a reload or rollout mechanism appropriate for the component type, and then verify new connections actually use the new credential. Do not equate "a refresh event occurred" with "every connection switched credentials."

Illustrative workflow for `orders`:

| Step | Evidence Required |
| --- | --- |
| Prepare new credential with runtime privileges | Database permissions are scoped strictly to the job |
| Provision new Secret version via workflow | Correct object/namespace and exact recipient set |
| Update processes or credential-holding components | Replicas converge onto the target configuration version |
| Verify functionality | Valid operations succeed; actions outside runtime privileges remain denied |
| Revoke old credential | Old credential no longer works at the target system |
| Clean up temporary permissions | No leftover Secret or expanded binding after cutover |

If using versioned Secret names, update references and the name allowlist in the corresponding Role, then remove permission for the old name after the planned transition window. Do not switch to permitting all Secrets just to avoid maintaining an allowlist.

Deleting a RoleBinding blocks subsequent data fetches under that permission, but it does not erase copies of credentials already in files, environment variables, or process memory. Similarly, deleting a Secret does not automatically invalidate a password in the database. Revocation must occur at the authoritative source, alongside handling remaining copies and associated processes.

## 12. Practice and Troubleshooting Discrepancies

### 12.1. Lab Exercise in a Test Namespace

Prepare runtime and migration Secrets with dummy data through the lab provisioning tool. Do not use real credentials and do not add values into the lesson repository.

Perform each option separately to clearly identify identities and data paths:

1. Deploy the volume option with `orders-runtime`, without granting Secret API permissions.
2. Verify the application receives both required properties and connects using the runtime account.
3. Verify GET/LIST Secrets for the runtime identity are both out of scope.
4. On a separate test deployment, apply the GET option for `orders-api-reader` and a contract-compliant client.
5. Run the permission matrix to confirm only GET on the runtime Secret in `payments` is permitted.
6. Observe actual requests at startup, on configuration changes, and during connection recovery; look for unexpected LIST/WATCH calls or unexpected Secret names.
7. Rotate the dummy credential, confirm replicas converge, and verify the old credential no longer works at the target.

If you need to verify blocking of indirect permissions, use only dummy workloads and credentials in the lab. The goal is to prove the runtime lacks capabilities to create/modify workloads or grant extra permissions, not to attempt extracting another workload's Secret.

### 12.2. Interpreting Errors at the Right Layer

| Symptom | Question to Check | Direction to Fix |
| --- | --- | --- |
| API-reading app receives 403 | Do identity, namespace, verb, and object name match the contract? | Fix the specific mismatch; do not grant wildcards |
| Client calls LIST despite configured name | Is batch, informer, an extra source, or another effective config active? | Choose a compliant read mode or switch data delivery path |
| Volume fails to mount | Do the Secret/keys exist in the right namespace? | Check references and provisioning; app GET permission will not fix this |
| File exists but app cannot read it | Are UID/GID, mode, and mount settings compatible? | Adjust file permissions for the process's needs |
| File exists but Spring misses property | Are import path, file names, and config phase right? | Fix the mapping; do not add API permissions if not using the API |
| `can-i` returns `yes` for out-of-scope Secret | Which binding or group grants extra permissions? | Narrow effective permissions after identifying the grant source |
| Secret changed but connections still use old credential | Have beans/pools/env vars been updated? | Trigger reload or rollout and verify at the target |
| API permission removed but old credential still works | Was the credential revoked at the target system? | Revoke it and clean up remaining copies |

A configuration meets its goal when sufficient evidence exists: the application performs valid work, out-of-scope actions are blocked at the appropriate layer, actual requests match the contract, and rotation leaves no old credentials valid beyond the permitted window.
