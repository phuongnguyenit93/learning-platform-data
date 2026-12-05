# Secret Read Permissions and the Risk of Exposing All Information in a Namespace

In the **Secret** chapter of the **SPRING_CLOUD_KUBERNETES** module, integrating a Spring application with Kubernetes must be paired with an explicit decision: **which process is permitted to read which secrets**. An application that starts successfully because it was granted broad permissions may simultaneously create an access path to credentials of many other systems.

This lesson examines `payments-service` in the `payments` namespace. The application only needs a single payment token. The goal is to understand read permission scope, design a Role matching Spring Cloud Kubernetes's actual requests, and verify permissions without putting Secret data into reports.

The manifests and commands below are hands-on examples in an environment where administration is permitted. The lesson does not require reading real Secret values to prove a permission is too broad.

## 1. Understanding the Scope of “All Information in a Namespace” Properly

Suppose the `payments` namespace contains the following Secrets:

| Secret | Intended Consumer | Protected Business Data |
| --- | --- | --- |
| `payments-api-credentials` | `payments-service` | Token to call payment gateway |
| `billing-db-credentials` | `billing-service` | Billing database credentials |
| `invoice-signing-key` | `invoice-service` | Invoice signing key |
| `registry-pull-credentials` | Deployment infrastructure | Image pull credentials |

The first application only needs the first row. If its identity is granted `list` on `secrets` without name restrictions in this namespace, access is no longer limited to the payment token.

Here, “all” refers to **the contents of Secrets within the granted permission scope**. That permission does not automatically become permission to read all ConfigMaps, Pods, databases, or every Kubernetes object in the namespace. However, obtained credentials can open a path to other systems, depending on the privileges of those credentials themselves.

For example, being able to read `billing-db-credentials` does not by itself prove the process can connect to the database. That also depends on networking, credential status, and database policies. Even so, losing credential confidentiality is already an incident that must be handled.

Nor does every cluster store long-lived ServiceAccount tokens as Secrets. Do not assume the Secret list always contains tokens usable for cluster administration.

## 2. Distinguishing `get`, `list`, and `watch`

When evaluating RBAC, consider the Kubernetes verb, resource kind, namespace, and resource name.

| Permission on `secrets` | Granted Capability |
| --- | --- |
| `get` with `resourceNames` | Directly read Secrets with the permitted names |
| `get` without name restriction | Read any single Secret in the namespace when its name is known |
| `list` without name restriction | Request the list of Secrets along with their data in the namespace |
| `watch` without name restriction | Receive events containing Secret objects; sensitive data may appear in event objects |

The API illustrates the difference between reading one object and reading a collection:

```http
GET /api/v1/namespaces/payments/secrets/payments-api-credentials
GET /api/v1/namespaces/payments/secrets
GET /api/v1/namespaces/payments/secrets?watch=true
```

All three use HTTP `GET`, yet during authorization Kubernetes distinguishes `get`, `list`, and `watch`. Do not infer the RBAC verb solely from the HTTP method. These endpoints are described in [Secret API](https://kubernetes.io/docs/reference/kubernetes-api/core/secret-v1/).

A common misconception is treating `list` as showing only names. In the full Secret representation, items in the response include the `data` field. Selecting a compact display table or requesting metadata does not turn `list` permission into a metadata-only read permission. The subject can still request the full representation within its authorization scope. Kubernetes highlights this risk in [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

### `get` by Name Still Reads the Entire Object

Suppose a Secret contains multiple keys:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: payments-api-credentials
  namespace: payments
type: Opaque
stringData:
  payments.api.token: DEMO_PAYMENT_TOKEN
  unrelated.admin.password: DEMO_ADMIN_PASSWORD
```

Both values above are dummy data. The example intentionally puts an unrelated key in the same object to illustrate a design to avoid.

An application using only `payments.api.token` does not mean the API returns only that key. Standard RBAC has no mechanism to grant `get` on an individual key inside `Secret.data`. If two groups of data require two different sets of readers, split them into two Secrets and design permissions accordingly. `data` and `stringData` structure is described in [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

## 3. Why Can “Read-Only” Permissions Still Cause Major Damage?

Consider the following rule:

```yaml
# Illustrates broad scope; not a recommended rule for the application.
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list", "watch"]
```

If this rule belongs to a Role in the `payments` namespace and is bound to the application's ServiceAccount, it allows reading Secrets beyond the need for one token. Lacking `create`, `update`, or `delete` does not prevent data from being exfiltrated.

Illustrative scenario:

```mermaid
flowchart TD
    A["payments-service process is compromised"] --> B["Attacker uses the process's API identity"]
    B --> C["API allows listing Secrets in payments"]
    C --> D["Secret data beyond application needs is collected"]
    D --> E["Credentials may be used at target systems"]
```

This is a scenario analysis, not a claim that an application has been attacked. The point to observe is that a request accepted by the API can still serve a purpose contrary to business needs.

Three protection layers address three different problems:

| Protection Layer | What It Protects | What Still Needs Handling |
| --- | --- | --- |
| TLS when calling the API | Data in transit | A valid subject with overly broad permissions |
| Encryption at rest | Data in the storage backend is protected accordingly | Responses already returned by the API to an authorized caller |
| RBAC restricting resources and verbs | Scope of permitted requests | How the application handles values after receiving them |

Base64 values in `data` can be restored to original data. It does not add confidentiality like cryptographic encryption; see [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/). There is no need to print or decode real values to illustrate the risk.

A useful evaluation criterion is: **if this process is compromised, whose additional data can the attacker ask the API to return?**

## 4. Designing Permissions for an Application Reading Only One Secret

Design assumptions:

- The application runs in `payments`.
- The Kubernetes identity is ServiceAccount `payments-app`.
- The client genuinely reads Secret `payments-api-credentials` directly by name.
- This loading path does not require `list` or `watch`.
- No other binding grants additional Secret permissions to this identity or its groups.

A ServiceAccount is an identity for the process; it is not the business token used to call the payment gateway. Creating a ServiceAccount does not automatically grant permission to read Secrets. See [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

### ServiceAccount, Role, and RoleBinding

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-app
  namespace: payments
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: payments-token-reader
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["payments-api-credentials"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: payments-token-reader
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: payments-app
    namespace: payments
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: payments-token-reader
```

Attach that identity to the Deployment's Pod template:

```yaml
spec:
  template:
    spec:
      serviceAccountName: payments-app
```

This is additional configuration for an existing Deployment, not a complete Deployment. The `payments` namespace must exist before applying namespaced resources.

Under the assumptions above, the manifest expresses a specific contract: `payments-app` may call `get` on one named Secret in `payments`. It does not express permission to read individual keys inside the Secret.

Objects and limiting by `resourceNames` are presented in [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### Name Restriction Must Take Effect on the API Side

Choosing a name in Spring configuration indicates which source the application wants to load. An RBAC rule indicates which sources the API is permitted to return. These two conditions must align.

If an application has broad read permissions and merely filters for one name itself, another piece of code running with the same identity can still request other Secrets. Choosing the right name in code does not narrow the identity's permissions.

The reverse can also happen: a name-restricted Role expresses the intended policy, yet the client calls `list` across the namespace before filtering by name. In that case the request does not match the `get` Role above and will be denied.

## 5. Matching Permissions with Spring Cloud Kubernetes Reading Paths

Before granting permissions, you must know whether the application obtains Secrets via the Kubernetes API, mounted files, or environment variables. For the API path, further identify the Spring Cloud Kubernetes version, client in use, and actual request types.

The [Secrets PropertySource documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html) describes selection by name, labels, multiple sources, and warnings about `list` permissions. Feature enablement and reading mechanism details must be verified against the project's version.

Do not take the `get` Role in section 4 as a default compatible configuration for every version, client, and loading mode.

| Integration Path Requirement | Decision to Make |
| --- | --- |
| Read a single Secret directly by name | Use name-restricted `get` permission if the client supports that path |
| List and then filter Secrets | Reassess `list` scope; do not grant more just to silence errors |
| Select multiple Secrets by labels | Identify the requests and data scope the API can return |
| Watch for changes | Additionally evaluate `watch` and the subject performing the watch |
| Read across multiple namespaces | Design permissions for each target namespace |

### Labels Do Not Automatically Create an RBAC Boundary

Suppose an application is configured to fetch only Secrets with label `app=payments-service`. If the identity has broad `list` on Secrets in the namespace, omitting the selector from a request can still fall within granted permissions.

Standard RBAC has no label field selector inside a Role rule to turn a Secret's label into a reader-restriction condition. Labels used to select data in a request do not automatically become authorization conditions.

For `list` or `watch` restricted by `resourceNames`, Kubernetes requires the client to send a matching `metadata.name` field selector. That is different from a label selector. Consider this only when the client's calling path genuinely supports it; do not assume the API will automatically filter a broad list request down to permitted names. See [referring to resources in RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#referring-to-resources).

### Each Feature Needs Its Own Permission Scope

DiscoveryClient, ConfigMap PropertySource, Secret PropertySource, Spring Cloud LoadBalancer, and Configuration Watcher serve different purposes. Needing to discover Services or monitor Pod health does not automatically justify reading Secrets.

In the example design, `payments-service` only needs to fetch the token at startup. If adding a watcher later, determine whether the watcher reads Secrets, which namespaces it watches, and which ServiceAccount it uses. Do not copy the watcher's permission set into every application Pod.

Conversely, disabling a Spring feature does not automatically delete previously granted RoleBindings. Feature configuration and authorization configuration must be managed together.

## 6. Checking Actual Permissions Without Outputting Secret Values

A single Role in a repository represents only one source of granted permissions. An identity can receive additional permissions via direct bindings, group bindings, or ClusterRoleBindings.

RBAC is additive and has no `deny` rules. Adding a narrow Role does not invalidate an existing broad grant. A RoleBinding referencing a ClusterRole scopes a namespaced resource grant to the binding's namespace; a ClusterRoleBinding can grant cluster-wide scope. See [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### Confirming the Pod's Exact ServiceAccount

For the lab Pod, replace `<pod-name>` with the Pod name:

```powershell
kubectl -n payments get pod <pod-name> -o 'jsonpath={.spec.serviceAccountName}'
```

The expected value is `payments-app`. If the Pod is running with a different ServiceAccount, test results for `payments-app` do not describe that Pod's identity.

An application can also use separately configured Kubernetes credentials. Therefore, confirm the client actually uses the intended in-cluster identity rather than only looking at the Pod template.

### Checking Both Identity and Groups

The following examples use PowerShell. The parameter array represents the ServiceAccount along with its associated standard groups:

```powershell
$reviewIdentity = @(
    '--as=system:serviceaccount:payments:payments-app'
    '--as-group=system:serviceaccounts'
    '--as-group=system:serviceaccounts:payments'
    '--as-group=system:authenticated'
)

kubectl auth can-i get secret/payments-api-credentials -n payments @reviewIdentity
kubectl auth can-i get secret/billing-db-credentials -n payments @reviewIdentity
kubectl auth can-i list secrets -n payments @reviewIdentity
kubectl auth can-i watch secrets -n payments @reviewIdentity
kubectl auth can-i get secret/payments-api-credentials -n finance @reviewIdentity
kubectl auth can-i list secrets --all-namespaces @reviewIdentity
```

When only the Secret grant from section 4 exists, the expected outputs in order are:

```text
yes
no
no
no
no
no
```

These checks query authorization without downloading Secret values. Command syntax and impersonation options are described in [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

The account running the commands must have permission to impersonate the identity and corresponding groups. If the error occurs at impersonation, you cannot yet conclude whether the ServiceAccount has read permission. Including groups in the check helps detect grants assigned to entire groups; ServiceAccount names and groups are explained in [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

`can-i` returning `yes` does not prove the Secret exists or that the application loaded the right data. Nor does it verify networking, CAs, configuration keys, or how beans use the token.

A test read using `-o name` avoids displaying values, yet the request itself can still receive the full Secret object on the client side. Trimming output is a data-handling measure; it does not change the request's permissions.

### When Results Are Broader Than Expected

If `list secrets` returns `yes`, look for grants that may apply to:

- ServiceAccount `payments/payments-app`.
- Group `system:serviceaccounts:payments`.
- Group `system:serviceaccounts`.
- Group `system:authenticated`.
- Additional identities or groups if the environment uses another authentication mechanism.

Anyone authorized to audit RBAC must inspect both relevant RoleBindings and ClusterRoleBindings. Do not randomly edit a narrow Role and hope a broad binding elsewhere disappears on its own.

## 7. Having No Direct Secret Read Permission Is Not Enough to Conclude Safety

You must also examine permissions that could create indirect read paths.

According to [RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/), permission to create workloads in a namespace can allow accessing mounted Secrets and using the permissions of other ServiceAccounts in the namespace, if no additional constraints prevent it.

Consider the design scenario:

1. A user is not allowed to call the API to read `invoice-signing-key`.
2. That user is, however, allowed to create arbitrary Pods in `payments`.
3. If the Pod is permitted to reference that Secret, a process inside the Pod can receive the data via a volume or environment variable.

Therefore, a `can-i get secret/... = no` result describes only the direct read path being queried. It does not describe every data access path.

The following capabilities also need to be evaluated in the specific workload context:

| Capability | Question to Answer |
| --- | --- |
| Create or modify workloads | Can someone swap the image, command, or referenced Secrets? |
| Choose ServiceAccount for Pod | Can someone run under a stronger identity? |
| Exec into containers | Which credentials does the container currently hold? |
| Access logs or diagnostic tools | Has secret data already been written there? |
| Modify roles or bindings | Are there controls preventing privilege escalation? |

This table is an analytical framework for the example, not a statement that every permission in the table automatically allows reading every Secret. Admission policies, Pod configuration, and combined permissions determine actual access paths.

If `payments-service` and `invoice-service` belong to two different trust levels, placing them in the same namespace should be re-evaluated. Namespaces help organize RBAC scope, but you should not assume workloads with arbitrary Pod-creation permissions in the same namespace are isolated from one another's secrets.

## 8. Choosing a Secret Delivery Path to Reduce Process Permissions

If an application only needs a few configuration values, consider delivering them via a volume or `secretKeyRef` instead of granting direct Secret API call permissions.

Example container configuration snippet:

```yaml
env:
  - name: PAYMENTS_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: payments-api-credentials
        key: payments.api.token
```

This is a fragment inside container configuration, not a complete Pod manifest. The Secret must reside in the same namespace as the Pod.

With this delivery path, Kubernetes infrastructure retrieves the Secret; the application process receives an environment variable. There is no need to grant `get secrets` to the application's own ServiceAccount just to perform this reference. Ways to use Secrets are described in [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

In the example, `PAYMENTS_API_TOKEN` can be resolved by Spring Boot under standard environment configuration rules. Ensure the application's key-naming contract matches, rather than keeping multiple overlapping token sources whose precedence is hard to reason about.

Choosing a delivery path requires balancing factors:

| Choice | Process Permission Scope | What Needs Further Design |
| --- | --- | --- |
| Direct API read | Process needs Kubernetes credentials and corresponding permissions | Restrict requests, identity, and loading sources |
| Environment variables | Can avoid granting Secret API permissions to the process | Updating values usually requires recreating containers |
| Volume | Can avoid granting Secret API permissions to the process | How the application re-reads files and picks up new values |

Changing the delivery path does not make the data non-sensitive. Anyone controlling the process can still read values the application legitimately receives.

If the application does not use any Kubernetes APIs, evaluate disabling automatic mounting of the ServiceAccount token. If it still uses DiscoveryClient or another API-calling feature, account for that feature's authentication path; do not disable tokens by rote formula.

## 9. Data Still Needs Protection After Entering Spring

RBAC restrictions reduce the number of Secrets that can be read. They do not prevent an application from leaking a token it legitimately received.

Examples of leak paths to eliminate in design:

- Printing the entire `Environment` or Secret response when debugging.
- Logging a configuration object whose `toString()` includes credentials.
- Writing HTTP client authorization headers into logs.
- Allowing broad access to dumps or diagnostic endpoints containing sensitive data.
- Putting manifests containing real values into repositories or test reports.

Spring Cloud Kubernetes has mechanisms to help sanitize Secret data in relevant Actuator endpoints; see [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html). Applying it must align with the version and how the application exposes endpoints. It cannot mask a statement that manually prints a token.

For this hands-on exercise, appropriate evidence looks like:

```text
Identity: payments/payments-app
Secret to read: payments/payments-api-credentials
Expected permission check: PASS
Out-of-scope permission check: PASS
Required property presence check: PASS
```

This is a report template, not output already executed on a cluster. There is no need to include the token, token length, or a Base64 copy to make the report more convincing.

## 10. Handling Overly Broad Secret Permissions When Discovered

A hypothetical operational scenario: `payments-service` only needs the payment token, yet verification shows its identity is permitted to `list` Secrets across the entire namespace.

Remediation should tie to the specific loading path:

1. **Identify the grant creating the broad permission.** Check identity, groups, and related bindings; a new Role alone is not enough to explain total permissions.
2. **Confirm the requests the application needs.** Distinguish read by name, read by label, batch, and change watching.
3. **Choose the appropriate scope.** Use name-scoped permissions when the client supports it; if broader permissions are required, re-evaluate namespaces or delivery paths.
4. **Roll out the change with verification.** Verify both the ability to load required credentials and the denial of out-of-scope permissions.
5. **Revoke excess grants.** Disabling a feature or changing Spring configuration does not perform this step automatically.
6. **Assess data that could have been accessed.** If there is evidence of credential exposure, rotate or revoke credentials at the target system per incident procedures.

This illustrates how to apply the process to the scenario. Rotating database credentials, payment tokens, or signing keys must follow each system's procedures; one RBAC action cannot replace all of them.

Revoking API permissions only blocks subsequent requests once the new policy takes effect. It does not erase data already loaded into memory, copied to logs, or extracted from a process. Therefore, fixing authorization and handling exposed credentials are related workstreams that each require separate evidence.

An explainable Secret read permission configuration must identify **the identity, namespace, Secret name, actual verbs, and data delivery path**. For `payments-service`, the end goal is sufficient permission to receive the payment token without gaining the ability to read credentials of other services merely because they share a namespace.
