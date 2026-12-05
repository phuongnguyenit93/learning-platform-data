# Checking Permissions with kubectl auth can-i

## Lesson Objectives

In the RBAC Authorization chapter of the Spring Cloud Kubernetes module, this lesson shows how to turn a Kubernetes API access error into concrete, repeatable permission checks.

After this lesson, you will be able to:

- Check the exact identity of an application or Configuration Watcher.
- Select the right verb, resource type, API group, namespace, and subresource.
- Distinguish allowed permissions, denied permissions, and failed check executions.
- Build a matrix of required permissions and required denials for each feature.
- Use check results to fix least-privilege permissions, then verify with real requests.

The illustrative commands use PowerShell. Operations creating or editing RBAC objects are for lab environments only; `can-i` commands themselves do not execute the business action being queried.

## 1. What Question Does This Command Answer?

Basic syntax:

```text
kubectl auth can-i VERB TYPE [-n NAMESPACE]
kubectl auth can-i VERB TYPE/NAME [-n NAMESPACE]
```

Examples:

```powershell
kubectl auth can-i list configmaps -n sck-auth-lab
kubectl auth can-i get configmaps/orders-api -n sck-auth-lab
```

The command asks the API server whether the request's identity is allowed to perform the described operation. The result is usually `yes` or `no`. You can add `--as` to check under an identity you are allowed to impersonate. [kubectl auth can-i documentation](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/)

Example full question:

```text
Is ServiceAccount orders-api in namespace sck-auth-lab
allowed to list configmaps in the core API group
within namespace sck-auth-lab?
```

A question is only meaningful when every component is right:

| Component | Example Value | Common Mistake |
| --- | --- | --- |
| Cluster/context | Selected lab cluster | Checking the wrong environment |
| Identity | `system:serviceaccount:sck-auth-lab:orders-api` | Using the current admin account |
| Verb | `list` | Checking `get` while the client is doing `watch` |
| Resource and group | `configmaps`, core group | Confusing resource type or API group |
| Namespace | `sck-auth-lab` | Using the default namespace from kubeconfig |
| Name/subresource if any | `orders-api`, or `log` | Omitting the name when the Role restricts by name |

Do not conclude "the application has permission" from a check that differs from the request the application actually sends.

### API Server Mechanism

In single-action check mode, `kubectl` uses `SelfSubjectAccessReview`. This is a request evaluating the permissions of the current identity against resource attributes or non-resource paths. [SelfSubjectAccessReview API](https://kubernetes.io/docs/reference/kubernetes-api/definitions/self-subject-access-review-v1-authorization/)

```mermaid
flowchart LR
    A[can-i command and attributes to check] --> B[Authenticate calling account]
    B --> C[Impersonation if requested and permitted]
    C --> D[Evaluate permissions via review API]
    D --> E[yes, no, or check error]
```

The review does not read the target ConfigMap, open a watch stream, or run the full Spring application. `can-i delete configmaps` does not delete any ConfigMap either.

## 2. Select the Right Cluster and Identity

### 2.1. Confirm the Context First

```powershell
kubectl config current-context
kubectl config view --minify
```

When working with multiple clusters, you can specify the context directly:

```powershell
kubectl --context=LAB_CONTEXT_NAME auth can-i list configmaps -n sck-auth-lab
```

Replace `LAB_CONTEXT_NAME` with the actual context. Keep the same context throughout the entire verification pass and when reading back RBAC objects.

You do not need `kubectl config view --raw` or to print tokens just to inspect the context name. Result reports should note the context and timestamp because permissions can change afterward.

### 2.2. Checking the Current Account and Checking the ServiceAccount Are Different

```powershell
# Ask permissions of the account in the current kubeconfig.
kubectl auth can-i list configmaps -n sck-auth-lab

# Ask under the ServiceAccount identity, when the operator is allowed to impersonate.
kubectl auth can-i list configmaps -n sck-auth-lab `
    --as=system:serviceaccount:sck-auth-lab:orders-api
```

If the current account is an administrator, the first line returning `yes` does not prove the application is allowed to do it.

For a running workload, read the identity from the Pod:

```powershell
kubectl -n sck-auth-lab get pods -l app=orders-api `
    -o 'custom-columns=NAME:.metadata.name,SERVICEACCOUNT:.spec.serviceAccountName'
```

Do not guess the ServiceAccount from the Deployment name. If the Pod uses `default`, check that exact identity or update the Pod template per design. `serviceAccountName` belongs to the Pod configuration; a RoleBinding only takes effect for the specified subject. [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/)

### 2.3. Impersonation Has Its Own Prerequisites

`--as` is not a way to bypass security. The API server must first permit the operator to impersonate the requested identity.

Example error:

```text
Error from server (Forbidden): ... cannot impersonate resource "serviceaccounts" ...
```

This is an error failing to execute the check under that identity. Do not record this result as "`orders-api` lacks permission to read ConfigMaps."

When group-based bindings are involved, reflect the ServiceAccount's groups accurately. Example for an operator permitted to impersonate both the identity and its corresponding groups:

```powershell
$ordersIdentity = @(
    '--as=system:serviceaccount:sck-auth-lab:orders-api',
    '--as-group=system:serviceaccounts',
    '--as-group=system:serviceaccounts:sck-auth-lab',
    '--as-group=system:authenticated'
)

kubectl auth can-i list configmaps -n sck-auth-lab @ordersIdentity
```

A ServiceAccount authenticates with the name `system:serviceaccount:<namespace>:<name>` and associated groups. Impersonation must be granted separately; do not grant this permission to the application itself just to run these checks. [Kubernetes authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)

Username/group impersonation helps verify corresponding policies, yet does not test the token mounted in the Pod. For policies also depending on UID or extra identity attributes, account for those attributes or test with real credentials in an authorized environment.

## 3. Select the Right Verb, Group, and Namespace

### 3.1. One kubectl Command May Need Multiple Verbs

| Operation to Check | Typical Queries |
| --- | --- |
| Read one ConfigMap by name | `get configmaps/orders-api` |
| List ConfigMaps | `list configmaps` |
| Client lists then watches | Separately check `list configmaps` and `watch configmaps` |
| Partially update ConfigMap | `patch configmaps/orders-api` |
| Create ConfigMap | `create configmaps` |

Examples:

```powershell
kubectl auth can-i get configmaps/orders-api -n sck-auth-lab @ordersIdentity
kubectl auth can-i list configmaps -n sck-auth-lab @ordersIdentity
kubectl auth can-i watch configmaps -n sck-auth-lab @ordersIdentity
```

All three are non-interchangeable. A client using an informer can fail initialization if granted only `get`, even though reading a single resource directly works.

Verbs are logical Kubernetes API operations. Do not equate every HTTP GET with the `get` verb: listing and watching are different cases.

### 3.2. Specify Group Names Explicitly When Needed

```powershell
kubectl auth can-i list services -n sck-auth-lab @ordersIdentity
kubectl auth can-i list endpoints -n sck-auth-lab @ordersIdentity
kubectl auth can-i list endpointslices.discovery.k8s.io -n sck-auth-lab @ordersIdentity
kubectl auth can-i get deployments.apps/orders-api -n sck-auth-lab @ordersIdentity
```

`configmaps`, `services`, and `endpoints` belong to the core API group. `endpointslices.discovery.k8s.io` specifies the `discovery.k8s.io` group; `deployments.apps` specifies the `apps` group.

You can check API names and scope with:

```powershell
kubectl api-resources --namespaced=true
```

If a warning appears stating the resource does not exist or cannot be resolved, fix the query before relying on the result. A misspelled name is not evidence about permissions on the real resource.

### 3.3. Distinguish One Namespace from Cluster-Wide

```powershell
kubectl auth can-i list configmaps -n sck-auth-lab @ordersIdentity
kubectl auth can-i list configmaps -n default @ordersIdentity
kubectl auth can-i list configmaps --all-namespaces @ordersIdentity
```

The three lines are three different questions. `--all-namespaces` asks about cluster-wide scope; it does not return a list of namespaces the identity can access. `no` on the last line does not negate `yes` in a specific namespace.

For cluster-scoped resources like Nodes, do not expect `-n` to narrow the resource into a namespace. Only check those resources when needed; a typical config-reading application does not need Node permissions by default.

## 4. Resource Names, Subresources, and Special Queries

### 4.1. Name-Restricted Roles

```powershell
kubectl auth can-i get configmaps/orders-api -n sck-auth-lab @ordersIdentity
kubectl auth can-i get configmaps/another-app -n sck-auth-lab @ordersIdentity
```

If the Role uses `resourceNames`, the two results can differ. Checking `get configmaps` without a name does not substitute for checking reads of a specific ConfigMap.

`can-i get configmaps/orders-api` can still return `yes` when the object does not exist yet: the question is permission to read that name, not whether the data exists.

With name restrictions applied to `list/watch`, also inspect the selector used by the actual request. Do not assume an informer can perform broad lists solely from named read permission. [RBAC: referring to resources](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#referring-to-resources)

### 4.2. Subresource Is Not a Pod Name

To query log read permission:

```powershell
kubectl auth can-i get pods --subresource=log -n sck-auth-lab @ordersIdentity
```

If checking for a specific Pod:

```powershell
kubectl auth can-i get pods/POD_NAME --subresource=log -n sck-auth-lab @ordersIdentity
```

Do not use `can-i get pods/log` as a substitute. With `TYPE/NAME` syntax, `log` is parsed as the Pod name; subresources are passed via `--subresource`. This is a difference that easily leads to wrong conclusions when diagnosing permissions. [How kubectl parses can-i requests](https://github.com/kubernetes/kubectl/blob/master/pkg/cmd/auth/cani.go)

Being able to read Pods does not automatically mean being able to read logs or exec into Pods. For Spring applications, these admin permissions must be evaluated separately, not added just because the client needs discovery.

### 4.3. Non-Resource Paths and Wildcards

Example querying a path on the Kubernetes API server:

```powershell
kubectl auth can-i get /healthz @ordersIdentity
```

This does not test the Spring application's HTTP `/actuator/health` or `/actuator/refresh`. Kubernetes RBAC and the application's endpoint protection layer control different targets.

A wildcard query like `kubectl auth can-i '*' '*' -n sck-auth-lab` is broader than specific needs. A `no` result does not mean every operation is forbidden; use a specific permission matrix for the work being diagnosed.


## 5. Reading Results: ALLOW, DENY, and ERROR

### 5.1. Do Not Lump Every Failure Into Missing Permissions

| Observed Result | How to Record | Next Action |
| --- | --- | --- |
| `yes` | `ALLOW` for the specific query at check time | Cross-check real requests and verify the application |
| `no` | `DENY` for the specific query | Read relevant Roles, bindings, and policies |
| `no` with reason or evaluation error | Not allowed; inspect full diagnostics | Do not ignore the explanation, especially authorizer errors |
| Impersonation forbidden | `ERROR`: could not check under desired identity | Use an operator authorized to run the check |
| `Unauthorized` or invalid credentials | `ERROR` at the authentication layer | Fix credentials/context |
| Cannot reach review API, timeout, DNS, or TLS | `ERROR` in the check | Check connectivity and review API access |
| Unresolvable resource or invalid command | `ERROR`/recheck the question | Fix syntax or API group |

`--quiet` suppresses normal output and retains only the exit code:

```powershell
kubectl auth can-i list configmaps -n sck-auth-lab @ordersIdentity --quiet
$canIExitCode = $LASTEXITCODE
```

An allowed result normally exits `0`; a denied result exits non-zero. However, execution errors can also exit non-zero, so never rely solely on the exit code to conclude a valid permission denial occurred. [kubectl result handling code](https://github.com/kubernetes/kubectl/blob/master/pkg/cmd/auth/cani.go)

In manual checks, preserve error messages and warnings. In automation, unknown errors should flag the check for review rather than passing as a negative test.

### 5.2. `yes` Has Clear Limits

`yes` does not prove:

- The queried object exists.
- The Pod uses the same credentials and namespace as the check.
- The client has network connectivity from the Pod to the API server.
- Being allowed to `create` means any manifest will pass admission or validation.
- The application has bound or applied the new configuration.
- Permission exists to call another application's HTTP endpoints.

Authorization is one step in Kubernetes request handling. Controls based on object contents can sit in subsequent admission phases. [Kubernetes authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/)

For example, `can-i create deployments.apps` does not submit an actual Deployment to test image policies, security contexts, or quotas. Similarly, Secret read permission does not prove the application used the Secret properly.

## 6. `--list` to Explore, Specific Queries to Confirm

```powershell
kubectl auth can-i --list -n sck-auth-lab @ordersIdentity
```

The list displays columns for resources, non-resource URLs, resource names, and verbs. Use it for orientation when it is unclear which permission groups an identity currently holds.

This mode uses `SelfSubjectRulesReview`. The list may be incomplete depending on authorizers and evaluation errors; do not treat it as an exhaustive replica replacing the API server's authorization decisions. [SelfSubjectRulesReview API](https://kubernetes.io/docs/reference/kubernetes-api/definitions/self-subject-rules-review-v1-authorization/)

Reasonable workflow:

1. Check `--list` to find investigation leads.
2. Ask the exact question matching the failing operation.
3. Inspect bindings if results do not match design.
4. Test the real request or inspect application behavior.

Do not read a `0` exit code from `--list` as "all desired permissions passed." This mode may succeed just in retrieving the list and still require checking warnings.

Do not combine `--list` with `--all-namespaces` to look for all cluster-wide permissions. Run checks per required namespace, and per cluster-wide request only when the feature truly needs it.

## 7. Build a Permission Matrix per Spring Cloud Kubernetes Feature

Instead of one question "Can this ServiceAccount run Spring Cloud Kubernetes?", build a table along actual access paths.

| Component or Feature | Permission Group to Check When Accessing API | What to Verify |
| --- | --- | --- |
| Application reading ConfigMaps | `get`, possibly `list/watch` on `configmaps` | Does client read directly, use lists, or use an informer? |
| Application reading Secrets | Corresponding permissions on `secrets` | Is API reading actively enabled? |
| DiscoveryClient | Read permissions for `services`, `endpoints`, `pods`, or EndpointSlices per implementation | Which client and mode are used? |
| Spring Cloud LoadBalancer | Permissions of the discovery mechanism it actually uses | Does the application itself call the API? |
| Configuration Watcher | Source read/watch permissions and needed target-discovery resources | Must check the Watcher's ServiceAccount |

Spring Cloud Kubernetes documentation lists common resources for discovery and configuration. Check your version and enabled features before finalizing the matrix. [Spring Cloud Kubernetes security](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html)

Example of an application only reading ConfigMaps while a separate Watcher monitors sources:

```text
orders-api:     check permissions of the application ServiceAccount.
config-watcher: separately check permissions of the Watcher ServiceAccount.
```

A `yes` for the application does not prove the Watcher has watch permissions. A `yes` for the Watcher does not grant source-reading credentials to the application either.

Do not add Secret, Pod log, or Deployment management permissions to the positive matrix when the application does not need them. Unneeded operations should appear in the negative matrix to catch over-permissioning.

If the application only uses DNS to call Services or receives config via volumes, verify whether it calls the API at all before requesting permissions. Unused features usually should not be "fixed" by adding RBAC.

## 8. Practice Exercise: Catch the Exact Missing `watch` Permission

### 8.1. Prerequisites

Execute on a lab cluster with an account authorized to:

- Create the namespace and objects in the manifest.
- Grant the described RBAC permissions.
- Impersonate the ServiceAccount and groups used in `$ordersIdentity`.

The lab does not require running a Spring image to test policies. When applying to a real application, add the Pod-side verification steps from the later section.

Assume the lab design needs `get/list/watch` on ConfigMaps, and does not need to read Secrets or write ConfigMaps. No other bindings grant extra permissions to the test identity and groups.

### 8.2. Create a Configuration Intentionally Missing `watch`

The manifest below creates the namespace, ServiceAccount, sample ConfigMap, and initial permission set. Use this dedicated namespace name to avoid altering other workloads.

```powershell
$authLabManifest = @'
apiVersion: v1
kind: Namespace
metadata:
  name: sck-auth-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: sck-auth-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api
  namespace: sck-auth-lab
data:
  feature-mode: standard
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: sck-auth-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-config-reader-binding
  namespace: sck-auth-lab
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: sck-auth-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-config-reader
'@

$authLabManifest | kubectl apply -f -
```

If the namespace already exists, verify it is your own lab and inspect pre-existing permissions before applying.

### 8.3. Record State Before Fixing

Use `$ordersIdentity` defined in section 2:

```powershell
kubectl auth can-i get configmaps/orders-api -n sck-auth-lab @ordersIdentity
kubectl auth can-i list configmaps -n sck-auth-lab @ordersIdentity
kubectl auth can-i watch configmaps -n sck-auth-lab @ordersIdentity
kubectl auth can-i patch configmaps/orders-api -n sck-auth-lab @ordersIdentity
kubectl auth can-i get secrets -n sck-auth-lab @ordersIdentity
kubectl auth can-i list configmaps -n default @ordersIdentity
```

Expected results respectively:

```text
yes
yes
no
no
no
no
```

The missing `watch` permission is an intentionally introduced defect. The remaining `no` results reflect desired boundaries.

If `watch` already returns `yes` before fixing, do not ignore it: the lab might have another binding granting permission. Investigate the permission source before using this experiment to evaluate changes.

### 8.4. Add Only the Permission the Feature Needs

```powershell
$ordersWatchRole = @'
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: sck-auth-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
'@

$ordersWatchRole | kubectl apply -f -
kubectl auth can-i watch configmaps -n sck-auth-lab @ordersIdentity
```

The new expected result is `yes`. Re-run the three negative checks at the end of the previous section; they must still return `no` per lab design.

There is no need to add wildcards, Secret permissions, or a ClusterRoleBinding to fix this exact error.

### 8.5. Confirm with Real Requests

```powershell
# Read the exact sample ConfigMap.
kubectl -n sck-auth-lab get configmap orders-api @ordersIdentity

# Execute the list and watch read path.
kubectl -n sck-auth-lab get configmaps --watch @ordersIdentity
```

Keep the watch terminal open and open another terminal, using an operator account with write permissions:

```powershell
kubectl -n sck-auth-lab annotate configmap orders-api lab-revision=2 --overwrite
```

The watch terminal must observe the update. Use `Ctrl+C` to end. Changing an annotation only verifies the watch stream; do not use it as proof that business configuration was refreshed.

The write operation is performed by the operator, not the application ServiceAccount. That is part of least-privilege design.


## 9. Automate a Small Matrix with PowerShell

After adding `watch` in the lab, you can run the matrix below. This is a check script you own, not an automated feature of Spring Cloud Kubernetes.

```powershell
$ordersChecks = @(
    @{ Name = 'config-get';   Verb = 'get';   Target = 'configmaps/orders-api'; Namespace = 'sck-auth-lab'; Expected = 'ALLOW' },
    @{ Name = 'config-list';  Verb = 'list';  Target = 'configmaps';            Namespace = 'sck-auth-lab'; Expected = 'ALLOW' },
    @{ Name = 'config-watch'; Verb = 'watch'; Target = 'configmaps';            Namespace = 'sck-auth-lab'; Expected = 'ALLOW' },
    @{ Name = 'config-patch'; Verb = 'patch'; Target = 'configmaps/orders-api'; Namespace = 'sck-auth-lab'; Expected = 'DENY' },
    @{ Name = 'secret-get';   Verb = 'get';   Target = 'secrets';               Namespace = 'sck-auth-lab'; Expected = 'DENY' },
    @{ Name = 'other-ns';     Verb = 'list';  Target = 'configmaps';            Namespace = 'default';      Expected = 'DENY' }
)

$ordersResults = foreach ($ordersCheck in $ordersChecks) {
    $canIArgs = @(
        'auth', 'can-i', $ordersCheck.Verb, $ordersCheck.Target,
        '--namespace', $ordersCheck.Namespace
    ) + $ordersIdentity

    $canIRaw = @(& kubectl @canIArgs 2>&1)
    $canICode = $LASTEXITCODE
    $canIText = (($canIRaw | ForEach-Object { $_.ToString() }) -join "`n").Trim()

    $canIDecision = 'REVIEW'
    if ($canICode -eq 0 -and $canIText -eq 'yes') {
        $canIDecision = 'ALLOW'
    } elseif ($canICode -eq 1 -and $canIText -eq 'no') {
        $canIDecision = 'DENY'
    }

    $canITestStatus = 'FAIL'
    if ($canIDecision -eq $ordersCheck.Expected) {
        $canITestStatus = 'PASS'
    }

    [pscustomobject]@{
        Check    = $ordersCheck.Name
        Expected = $ordersCheck.Expected
        Actual   = $canIDecision
        ExitCode = $canICode
        Status   = $canITestStatus
        Detail   = $canIText
    }
}

$ordersResults | Format-Table Check, Expected, Actual, ExitCode, Status

$ordersFailures = @($ordersResults | Where-Object { $_.Status -ne 'PASS' })
if ($ordersFailures.Count -gt 0) {
    $ordersFailures | Format-List *
    throw 'Permission matrix failed; inspect each result and Detail.'
}
```

This template only classifies `ALLOW/DENY` when the output matches the simple expected format. If there are warnings, `no` accompanied by diagnostics, or connection errors, it keeps `REVIEW` and fails the run so an operator inspects it.

This classification policy is intentionally conservative. For larger automation systems, use the structured review API to inspect `allowed`, `reason`, and `evaluationError`, while handling API call failures separately. Do not discard diagnostic information just to make a matrix green.

Never mark `DENY` for a permission the application actually needs. Expectations must be written from feature design, not adjusted to match current output just to make tests pass.

The matrix is only valid for the context, identity, and time it was executed. After changes to Roles, RoleBindings, ClusterRoleBindings, or feature configuration, re-run affected rows.

## 10. From a Spring Error to the Right can-i Query

Example log:

```text
User "system:serviceaccount:sck-auth-lab:orders-api"
cannot watch resource "configmaps" in API group ""
in the namespace "sck-auth-lab"
```

Translate into:

```powershell
kubectl auth can-i watch configmaps -n sck-auth-lab @ordersIdentity
```

If the check returns `no`, read the relevant Role and binding using an operator account:

```powershell
kubectl -n sck-auth-lab get role orders-config-reader -o yaml
kubectl -n sck-auth-lab get rolebinding orders-config-reader-binding -o yaml
```

Cross-check one by one:

1. Do `subjects` have the right ServiceAccount and namespace?
2. Does `roleRef` have the right Role name and kind?
3. Do `rules` have the right API group, resource, and `watch` verb?
4. Is the client selecting the right namespace?

If the check returns `yes` yet the application is still denied, do not immediately open more permissions. First verify fresh logs, the current Pod, the requested namespace, and actual credentials. The application might be running under a different ServiceAccount or using a separately mounted kubeconfig.

For failures on other resources, adapt the query from the logs rather than mechanically reusing ConfigMap commands. For example, an EndpointSlice error requires checking `endpointslices.discovery.k8s.io`, not just `endpoints`.

If a negative check unexpectedly returns `yes`, inspect RoleBindings, ClusterRoleBindings, and group bindings. RBAC permissions are summed from active links; a narrow Role does not cancel out another broad permission. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)

## 11. Cross-Check from the Pod Environment and Application Behavior

Impersonation commands run from the operator's machine test policy, without traversing Pod networking. Therefore, once permissions align, verify the real execution path:

- Which ServiceAccount does the actual Pod use?
- Does the client use in-cluster credentials or an external configuration?
- Are credentials provisioned/mounted as designed?
- Can the Pod reach the API server and verify TLS?
- Does the client read the right namespace and configuration source?
- Has Spring actually read and applied the expected values?

If the application container includes `kubectl`, you can test using the container's current credentials through an approved operational channel. Do not assume a Spring image includes `kubectl`, a shell, or diagnostic tools; nor do you need to install them just to finish this check.

If using a diagnostic Pod with the same ServiceAccount, the results verify policy for that identity yet might not reproduce the exact NetworkPolicy, labels, credentials, or environment of the application Pod.

Never copy tokens into chat or logs. Credential discrepancies must be investigated through proper operational tooling.

For Configuration Watcher, additionally verify target discovery and refresh delivery. For target applications, verify reloading and applying configuration. A `can-i watch configmaps=yes` result solves only the source-watching permission part.

## 12. Quick Diagnostic Table

| Symptom | Possibilities to Check | Next Step |
| --- | --- | --- |
| Developer can read, application cannot | Two different identities | Read the Pod's ServiceAccount, test with that identity |
| `get=yes`, `watch=no` | Only direct read permission granted | Determine if client needs watching; add exact verb if needed |
| `yes` in one namespace, `no` with `-A` | Permissions are namespace-scoped only | Check each needed namespace, avoid unwarranted widening |
| `get pods=yes`, log read fails | Missing subresource permission or missing right name | Check `--subresource=log` |
| `--list` shows warnings or missing items | Rules review incomplete | Ask specific questions with access review |
| Impersonation forbidden | Operator lacks permission to impersonate identity | Have an authorized operator run the check |
| `no` with authorizer error | Denial includes an evaluation error | Preserve diagnostics, investigate authorizer before editing Role |
| TLS/timeout error | Could not complete the check | Check context, endpoint, CA, and connectivity |
| `yes` yet real read reports `NotFound` | Permitted, yet data absent under that name/namespace | Verify existence with an authorized account |
| All positive and negative checks return `yes` | May be using overly broad permissions | Confirm identity then locate out-of-design permission grants |
| API permissions right, refresh still `403` | App endpoint has its own protection layer | Check HTTP authentication/authorization on the endpoint |

## 13. Completion Criteria and Self-Check

The practice is complete when:

- The checked cluster/context, identity, and namespace are clearly recorded.
- Each required permission has its own query and allowed result.
- Out-of-scope operations remain denied per design.
- Impersonation, network, or review API errors are not recorded as passed negative tests.
- At least one real read/watch request is executed to cross-check policy.
- When applied to Spring, verification covers the Pod and corresponding app behavior.

Answer the following questions:

1. **Does `kubectl auth can-i get configmaps` returning `yes` under an admin prove the app can read configuration?** No. You need the exact identity and real requests.
2. **Does `can-i watch configmaps` returning `yes` prove an informer can start?** Not yet. It may still need `list`, credentials, networking, and matching namespace configuration.
3. **Why not use `can-i get pods/log` to check log read permissions?** Because that syntax represents a resource name; use `--subresource=log` for subresources.
4. **Does a non-zero exit code always mean permission was denied?** No. Execution errors must be distinguished from authorization evaluation results.
5. **Does `no` at all-namespaces scope negate permission in a specific namespace?** No. Those are two different question scopes.
6. **Does `yes` for a ConfigMap prove that object exists?** No. An actual read is needed to verify existence.
7. **If a negative check returns `yes`, can you add a narrow Role to block broad permissions?** No. You must address the active broad permission grant.

The value of `kubectl auth can-i` lies in asking the exact right question and respecting the limits of the result. With Spring Cloud Kubernetes, use it to verify each permission serving your chosen features, then connect the results to real access paths and application behavior.
