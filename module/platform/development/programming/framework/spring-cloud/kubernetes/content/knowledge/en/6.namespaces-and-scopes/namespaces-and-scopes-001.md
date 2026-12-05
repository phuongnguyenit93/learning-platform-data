# Default Namespace and How to Determine the Application Namespace

## Lesson Objectives

A namespace is an important part of identity in Kubernetes. The same Service, ConfigMap, or Secret name can exist in multiple namespaces and represent different resources. A kubectl command, a Pod, and a Kubernetes client can have different default namespaces; without explicitly defining the scope, an application can easily read the wrong configuration, call the wrong Service, or receive hard-to-explain NotFound and Forbidden errors.

This lesson belongs to the **Namespaces and Scopes** chapter of the **SPRING_CLOUD_KUBERNETES** module. The module covers integrating Spring applications with Kubernetes via DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher, while practicing RBAC authorization, configuration updates, Pod health monitoring, and selecting the Spring Cloud Kubernetes features actually needed for deployment.

After this lesson, you will be able to:

- Distinguish the default namespaces of kubectl, Pod, and Kubernetes client.
- Determine the namespace of a running application from Pod metadata or mounted files.
- Understand namespaced and cluster-scoped scopes.
- Use the correct namespace when calling Service, ConfigMap, Secret, and the Kubernetes API.
- Avoid errors caused by mismatched scopes across context, namespace, ServiceAccount, and RBAC.
- Design a clear namespace configuration for Spring Cloud Kubernetes.

## 1. What is a Namespace?

A namespace is a logical scope for grouping and isolating multiple resources within the same cluster. A namespaced resource is identified by the pair:

    namespace + name

For example:

    team-a/order-service
    team-b/order-service

The two Services above have the same name but are two different objects. DNS, RBAC, quotas, and NetworkPolicies can make their behavior different.

Namespaces help:

- separate environments or teams;
- restrict permissions using Roles and RoleBindings;
- apply quotas and limit ranges;
- organize Services, Deployments, ConfigMaps, and Secrets;
- separate logs, metrics, and operational processes.

A namespace is not an independent cluster. Pods in two namespaces can still communicate if DNS, NetworkPolicy, and application permissions allow it. A namespace also does not automatically encrypt or protect Secrets; security also depends on RBAC, storage encryption, auditing, and credential procedures.

## 2. Namespaced and cluster-scoped

### 2.1. Namespaced resources

Resources that are typically namespaced:

- Pod;
- Deployment;
- ReplicaSet;
- Service;
- ConfigMap;
- Secret;
- ServiceAccount;
- Role;
- RoleBinding;
- Job;
- HPA.

When calling the API or kubectl, these resources usually require a namespace. If not explicitly specified, the tool uses the default namespace from the context or client configuration.

### 2.2. Cluster-scoped resources

Some resources do not belong to a namespace:

- Node;
- Namespace;
- ClusterRole;
- ClusterRoleBinding;
- PersistentVolume;
- CustomResourceDefinition.

You cannot change the scope of a cluster-scoped resource by adding a namespace to the URL. RBAC also distinguishes a Role within a namespace from a ClusterRole that can be used for a broader scope.

### 2.3. Custom Resource Scope

A CRD can declare a Namespaced or Cluster scope. Clients must read the CRD schema or resource documentation to know whether to pass a namespace. Do not infer the scope solely from the kind name.

## 3. Multiple types of default namespaces

The word "default" needs to be understood in context:

| Context | Where the namespace is determined | Impact |
| --- | --- | --- |
| kubectl | kubeconfig context | Commands: get, describe, logs, and apply |
| Pod | metadata.namespace | Resource of the running workload |
| Service DNS | namespace of the Service | Resolution name and call target |
| ServiceAccount | namespace of the Pod and object | Authentication identity |
| Kubernetes client | in-cluster config, kubeconfig, or code | Which namespace API requests go to |
| Spring config | property or configuration source | Where the integration reads resources from |

Do not see that kubectl is in namespace team-a and conclude that the Pod also belongs to team-a. kubectl is an external tool; Pod metadata is the workload's identity.

## 4. Default namespace of kubectl

### 4.1. Context determines the namespace

kubectl uses a context in kubeconfig. A context usually contains a cluster, user, and default namespace. Check before reading or modifying resources:

    kubectl config current-context
    kubectl config get-contexts
    kubectl config view --minify

If the context does not have a namespace, kubectl usually uses the default namespace according to the command's behavior. Therefore, runbooks should explicitly specify the namespace using the -n option:

    kubectl get pods -n team-a
    kubectl get service inventory -n team-a

### 4.2. Why doesn't the command see the resource?

The following command may return no Pods even though the Pod exists:

    kubectl get pods

Possible causes are:

- the context is currently in another namespace;
- the resource belongs to another namespace;
- the user does not have permission to list Pods in that namespace;
- the Pod does not exist or has been deleted.

Check all namespaces only when the user has permission and the diagnostic scope allows it:

    kubectl get pods --all-namespaces

In a multi-tenant environment, you should not request permission to view all namespaces by default just for convenience.

### 4.3. The -n option

The -n option applies to the running command. It does not change the Pod's namespace or the persistent context:

    kubectl get deployment order-service -n team-a

Specifying -n explicitly makes commands repeatable and reduces the risk of running against the wrong context. When applying a manifest, the namespace in the file and the namespace on the command need to be checked together.

## 5. Namespace of a Pod

### 5.1. metadata.namespace

A namespaced Pod has the metadata.namespace field:

    metadata:
      name: order-service-abcde
      namespace: team-a

If the manifest does not specify a namespace, the object may be created in the default namespace of the request or the namespace chosen by the deployment tool. Do not omit this field in production manifests if the namespace is part of the contract.

### 5.2. Downward API

A Pod can receive its own namespace via the Downward API:

    env:
      - name: POD_NAMESPACE
        valueFrom:
          fieldRef:
            fieldPath: metadata.namespace

A Spring application can use this variable to log context or select the ConfigMap scope when the design allows:

    POD_NAMESPACE=team-a

Do not override the namespace with a build-time value if the application is deployed across multiple namespaces. Runtime metadata reflects where the Pod is actually running.

### 5.3. ServiceAccount namespace file

An in-cluster client can read the namespace mounted along with the ServiceAccount according to cluster policy. The path and mount mechanism may vary depending on token projection or runtime, so use an official helper or verify the deployed path.

The namespace file only indicates the Pod namespace. It does not grant permissions and does not prove that the required ConfigMap or Service is in the same namespace.

## 6. Namespace of Service and DNS

### 6.1. Short name within the same namespace

If the inventory Service is in namespace team-a, a Pod in the same namespace can usually call:

    http://inventory

The Pod's DNS resolver appends search domains based on the namespace. The same short name can point to a different Service when the Pod is in a different namespace.

### 6.2. Calling across namespaces

You can use:

    http://inventory.team-a

Or the fully qualified name according to the cluster domain:

    http://inventory.team-a.svc.cluster.local

The cluster domain can differ between environments. Do not hardcode cluster.local if the infrastructure does not guarantee that value.

### 6.3. Namespace does not replace NetworkPolicy

Being able to resolve a DNS name does not mean the request is allowed through. Cross-namespace calls also depend on NetworkPolicy, firewall, service mesh, port, protocol, and backend readiness.

## 7. Namespace of ConfigMap and Secret

ConfigMaps and Secrets are typically namespaced. A Pod in team-a cannot automatically read a resource of the same name in team-b:

    team-a/order-service-config
    team-b/order-service-config

If the application needs configuration in another namespace, you must design the client namespace, ServiceAccount, RoleBinding, NetworkPolicy, and security scope explicitly. Renaming a resource does not grant cross-namespace permissions.

References in the Pod spec are normally resolved in the Pod's namespace:

    volumes:
      - name: application-config
        configMap:
          name: order-service-config

The resource referenced here is looked up in the Pod's namespace. Volume references do not automatically cross namespaces.

## 8. Namespace and ServiceAccount

ServiceAccounts are also namespaced:

    serviceAccountName: order-service

The full identity is typically represented as:

    system:serviceaccount:team-a:order-service

A RoleBinding in team-a can bind a Role to the team-a ServiceAccount. If it needs to read resources in team-b, you must review a RoleBinding in team-b or a broader permission mechanism according to policy. A ServiceAccount with the same name in team-b does not grant permissions to the team-a identity.

When receiving a 403, check:

1. Which namespace is the Pod in?
2. Which ServiceAccount does the Pod use?
3. Does the RoleBinding assign the correct subject namespace?
4. Which namespace is the target resource in?
5. Does the rule have the appropriate resources and verbs?

Do not grant cluster-admin just because a client needs to read one ConfigMap in another namespace.

## 9. Namespace in the Kubernetes client

A client running inside a Pod typically obtains the API host, CA, and ServiceAccount credentials from the environment or mounted filesystem. The namespace can be obtained from Pod metadata, the namespace file, or explicit configuration.

The application needs to decide whether to:

- read resources only in the current namespace;
- read a single fixed configured namespace;
- read multiple namespaces;
- read cluster-scoped resources.

Do not let the client guess the namespace from the Service name. Namespace is a separate field and needs to be passed explicitly in API calls.

Clients running outside the cluster typically use the kubeconfig context. The kubeconfig default namespace may differ from the Deployment namespace. A CI job may apply manifests into a namespace passed by the pipeline, while kubeconfig still has a different default namespace.

Spring Cloud Kubernetes can obtain the namespace from in-cluster metadata, properties, client context, or default implementations. Property names and behavior depend on the module and release. When configuring discovery or config, you must verify the effective namespace using logs, metrics, or a safe request.

## 10. Namespace of DiscoveryClient and LoadBalancer

Discovery can be limited to the current namespace or expanded by design:

| Scope | Benefits | Costs and risks |
| --- | --- | --- |
| Current namespace | Narrow permissions, easy-to-understand service names | Cannot see services in other namespaces |
| Single fixed namespace | Clear contract for dependencies | Requires cross-namespace RBAC |
| Multiple namespaces | Supports shared platforms | Cache, permissions, and service names are easily confused |
| Cluster-wide | Broad visibility | Large permissions and risk of metadata exposure |

If two namespaces both have an inventory Service, multi-namespace discovery needs namespace metadata so instances are not mixed. The service ID inventory alone is not enough if names are not unique across the cluster.

The string:

    http://inventory

can be a Service DNS in the current namespace or a service ID returned by DiscoveryClient. When changing a dependency's namespace, check the URL, discovery scope, DNS search domain, NetworkPolicy, RBAC, and old instance caches.

## 11. Namespace and Configuration Watcher

Configuration Watcher needs to know which resources are being watched. If the watcher observes namespace team-a while the ConfigMap is in team-b, events will not arrive unless the scope and permissions match.

The design needs to state:

- which namespace the watcher runs in;
- which ConfigMaps and Secrets are watched;
- which namespace the applications receiving notifications belong to;
- where the Role or ClusterRole grants list/watch;
- whether cross-namespace events are permitted for security;
- how each replica receives updates.

Resources with the same name in two namespaces can emit different events. Watcher logs should record the namespace and resource name, but must not log Secret data.

## 12. Namespace, RBAC, and permission scope

A Role only describes permissions within a single namespace:

    apiVersion: rbac.authorization.k8s.io/v1
    kind: Role
    metadata:
      name: order-config-reader
      namespace: team-a
    rules:
      - apiGroups: [""]
        resources: ["configmaps"]
        verbs: ["get"]

The Role above does not grant permission to read team-b ConfigMaps. RoleBindings are also namespaced and must bind the correct subject. ClusterRoleBindings have a broader scope and should only be used when explicitly required.

Check permissions against the exact identity:

    kubectl auth can-i get configmaps \
      --as=system:serviceaccount:team-a:order-service \
      -n team-a

And check another namespace if the use case involves cross-namespace access:

    kubectl auth can-i get configmaps \
      --as=system:serviceaccount:team-a:order-service \
      -n team-b

The two queries can yield different results. Do not grant cluster-admin just because a client needs to read one ConfigMap in another namespace.

## 13. Namespace, quota, and manifest

Namespaces are also tied to quotas and limit ranges. A Pod can be Pending because the namespace has exhausted its CPU, memory, or object count quota. When investigating, distinguish namespace quota from node capacity.

Production manifests should make the namespace explicit:

    apiVersion: apps/v1
    kind: Deployment
    metadata:
      name: order-service
      namespace: team-a

If manifests are rendered per environment, the pipeline must ensure the namespace is non-empty and does not accidentally point to production. kubectl's -n option only applies to the command; it does not change the Pod's metadata or the persistent context.

Do not rely on the namespace name as the sole security mechanism. Credentials and policies need to be protected independently.

## 14. Process for determining the application's namespace

When inspecting a Pod or Spring service, follow this order:

1. Identify the cluster and context being observed.
2. Read metadata.namespace of the Deployment or Pod.
3. Read serviceAccountName and the full identity.
4. Read Service, ConfigMap, and Secret references.
5. Check selectors and Service endpoints in the correct namespace.
6. Check which scope discovery or config integration is configured with.
7. Check RoleBindings and resource namespaces.
8. Perform a smoke test using the properly scoped DNS or service ID.

Common read-only commands:

    kubectl get deployment order-service -n team-a -o yaml
    kubectl get pod -l app=order-service -n team-a -o wide
    kubectl get service order-service -n team-a
    kubectl get configmap order-service-config -n team-a
    kubectl get serviceaccount order-service -n team-a
    kubectl get rolebinding -n team-a

Do not draw conclusions from the kubectl context alone. Inspect the actual namespace on the object.

## 15. Diagnostic scenarios

### ConfigMap NotFound

Check which namespace the Pod is in, where the ConfigMap exists, where the client obtains its namespace from, whether the key name is exact, and whether the config integration has a different default scope. Copying a resource name into configuration does not grant cross-namespace permissions.

### Discovery does not see inventory

Check the Service namespace, DNS vs. service ID, discovery scope, Ready endpoints, list/watch permissions, and NetworkPolicy. A Service existing in another namespace is not enough for requests to work.

### 403 when reading Secret

Identify the identity in the form:

    system:serviceaccount:<pod-namespace>:<service-account>

Then check the RoleBinding in the namespace containing the Secret. Do not fix it by granting permission to read all Secrets in the cluster.

### kubectl sees the Pod but the application does not see the resource

The kubectl user and the Pod ServiceAccount are two different identities. kubectl's permissions do not represent the application's ServiceAccount.

## 16. Common misconceptions

**kubectl's namespace is the application's namespace.** The context is only the command's default scope; Pod metadata determines the workload namespace.

**Same Service name means same endpoint.** Service identity includes both namespace and name.

**Knowing a ConfigMap name lets you mount a resource from another namespace.** References in a Pod spec are normally resolved within the Pod's namespace.

**If DNS works across namespaces, RBAC also works.** DNS and RBAC are two separate layers.

**A ServiceAccount with the same name in another namespace is the same identity.** ServiceAccounts are namespaced.

**A ClusterRole always requires a ClusterRoleBinding.** A ClusterRole can be bound within a namespace scope using a RoleBinding depending on the design.

## 17. Checklist for determining namespace

- [ ] Cluster and kubectl context confirmed.
- [ ] Namespace on Deployment or Pod read directly.
- [ ] ServiceAccount and full identity identified.
- [ ] Service name paired with namespace.
- [ ] ConfigMap and Secret located in the expected namespace.
- [ ] Discovery and watcher have clear scopes.
- [ ] Role and RoleBinding located in the right namespace.
- [ ] Cross-namespace permissions granted intentionally.
- [ ] NetworkPolicy allows the intended connection path.
- [ ] Runbook records explicit namespaces.

## 18. Self-check for understanding

**Question 1: How is a namespaced resource identified?**

By the pair of namespace and name. The same name in two namespaces represents two different objects.

**Question 2: How do you know which namespace a Pod is running in?**

Read metadata.namespace of the Pod or Deployment, or pass the namespace via the Downward API. Do not infer it solely from kubectl's default namespace.

**Question 3: Is calling the inventory Service in team-a by its short name from a Pod in team-b guaranteed to be correct?**

No. A short name uses the current namespace's search domain. You should use a namespaced name or full DNS according to the design, and then verify NetworkPolicy and endpoints.

**Question 4: Why can kubectl read a ConfigMap while the Pod gets a 403?**

kubectl and the Pod use two different identities. kubectl's permissions do not represent the application's ServiceAccount.

**Question 5: Does a Pod's namespace file grant API permissions?**

No. It only provides namespace information. Authentication comes from the token or credentials, while permissions are determined by RBAC.

## Conclusion

A namespace is part of scope and identity, not a decorative value in a manifest. To determine where an application is running, inspect the metadata of the Pod, ServiceAccount, Service, ConfigMap, and Secret, while distinguishing the kubectl namespace from the runtime namespace.

Spring Cloud Kubernetes, DiscoveryClient, and the Kubernetes client only work properly when scope is clearly designed: which namespace a service ID resolves in, where ConfigMaps and Secrets are read from, which resources the watcher monitors, and what permissions the ServiceAccount has. Writing explicit namespaces, verifying cross-namespace access intentionally, and using least privilege make the system easier to operate and prevent many NotFound, 403, DNS, and empty-discovery issues.
