# Distinguishing Namespace Scope from Cluster-Wide Scope

## Lesson Objectives

Kubernetes has resources that belong to a single namespace and resources that belong to the entire cluster. Distinguishing these two scopes is essential for writing correct API requests, manifests, RBAC rules, discovery scopes, and runbooks. If scopes are confused, a client might send a namespace for a cluster-scoped resource, grant an overly broad ClusterRoleBinding, or assume a Service in one namespace can be read just like a Service in another namespace.

This lesson belongs to the **Namespaces and Scopes** chapter of the **SPRING_CLOUD_KUBERNETES** module. The module covers integrating Spring applications with Kubernetes via DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher, while practicing RBAC authorization, configuration updates, Pod health monitoring, and selecting the Spring Cloud Kubernetes features actually needed for deployment.

After this lesson, you will be able to:

- Distinguish namespaced resources from cluster-scoped resources.
- Determine scope from kind, API discovery, or CRD schemas.
- Read the right API path and kubectl usage for each scope.
- Design Roles, RoleBindings, ClusterRoles, and ClusterRoleBindings following least privilege.
- Understand how scope affects Spring Cloud Kubernetes, discovery, ConfigMaps, and Secrets.
- Diagnose NotFound, Forbidden, and wrong-namespace requests.

## 1. Scope is part of the API contract

A Kubernetes resource can be identified by:

    group + version + resource + namespace + name

For namespaced resources, namespace is part of the identity. For cluster-scoped resources, namespace does not exist in the identity.

For example:

    team-a/order-service
    team-b/order-service

The two objects above can share the same name while differing in namespace. Conversely, a Node named worker-01 is a cluster-level object; there is no team-a/worker-01.

| Scope | Identity | Examples |
| --- | --- | --- |
| Namespaced | namespace + name | Pod, Service, ConfigMap, Secret, Deployment |
| Cluster-scoped | name across the entire cluster | Node, Namespace, PersistentVolume, CRD |

Scope affects more than just where an object is stored. It affects API URLs, RBAC, kubectl, discovery, cleanup, quotas, and the blast radius of operations.

## 2. Namespaced resources

Resources that are typically namespaced:

- Deployment;
- Pod;
- Service;
- ConfigMap;
- Secret;
- ServiceAccount;
- Role;
- RoleBinding;
- Endpoints or EndpointSlice;
- Job;
- HorizontalPodAutoscaler.

Example manifest:

    apiVersion: v1
    kind: Service
    metadata:
      name: inventory
      namespace: team-a

The inventory Service in team-a is different from the inventory Service in team-b. Clients must pass the right namespace or use namespaced DNS.

General API path of a namespaced resource:

    /apis/<group>/<version>/namespaces/<namespace>/<resource>

Core resources typically take the form:

    /api/v1/namespaces/<namespace>/pods

Users should not manually concatenate URLs when a library provides a typed API, yet they still need to understand how the namespace fits into the path.

## 3. Cluster-scoped resources

Some resources do not belong to a namespace:

- Namespace;
- Node;
- PersistentVolume;
- ClusterRole;
- ClusterRoleBinding;
- CustomResourceDefinition;
- StorageClass;
- PriorityClass;
- APIService.

A cluster-scoped resource has a unique name within the cluster:

    worker-01
    team-a
    order-service.example.io

General API path:

    /apis/<group>/<version>/<resource>

There is no namespaces/<namespace> segment. Adding a namespace to a cluster-scoped resource does not make it namespaced.

Cluster-scoped operations usually have a large blast radius. Modifying a StorageClass can affect many workloads, deleting a CRD can affect all custom objects, and modifying a ClusterRoleBinding can alter permissions across the entire cluster.

## 4. Determining scope from API discovery and CRDs

API discovery provides group, version, resource name, kind, whether namespaced is true or false, and supported verbs. When code handles resources dynamically, inspect discovery or a managed catalog instead of hardcoding every scope.

For a CRD, read its schema:

    spec:
      scope: Namespaced

or:

    spec:
      scope: Cluster

Distinguish two layers:

1. The CRD definition itself is a cluster-scoped resource.
2. Instances of the custom resource can be namespaced or cluster-scoped according to spec.scope.

Do not infer scope solely from the kind name or manifest filename.

## 5. kubectl and scope

Examples of namespaced commands:

    kubectl get pods -n team-a
    kubectl get service inventory -n team-a
    kubectl get configmap order-service-config -n team-a
    kubectl get deployment order-service -n team-a

Examples of cluster-scoped commands:

    kubectl get nodes
    kubectl get namespaces
    kubectl get persistentvolumes
    kubectl get storageclasses
    kubectl get customresourcedefinitions

The -n option only defines the scope of kubectl's request. It does not turn a cluster-scoped resource into a namespaced one and does not change the object's scope.

Before concluding NotFound:

1. Identify the kind and API group.
2. Determine whether it is namespaced or cluster-scoped.
3. Check the context and permissions.
4. Run the appropriate command with or without a namespace.

## 6. RBAC by scope

A Role is a namespaced object describing permissions within a single namespace:

    apiVersion: rbac.authorization.k8s.io/v1
    kind: Role
    metadata:
      name: order-config-reader
      namespace: team-a
    rules:
      - apiGroups: [""]
        resources: ["configmaps"]
        verbs: ["get"]

The Role above does not grant permission to read team-b ConfigMaps and does not grant permissions for cluster-scoped resources.

A ClusterRole is a cluster-scoped object. It can describe permissions for cluster-scoped resources or be bound into a single namespace via a RoleBinding:

    apiVersion: rbac.authorization.k8s.io/v1
    kind: ClusterRole
    metadata:
      name: inventory-reader
    rules:
      - apiGroups: [""]
        resources: ["services"]
        verbs: ["get", "list"]

A ClusterRole does not grant permissions to anyone on its own. Permissions take effect through a RoleBinding or ClusterRoleBinding.

A RoleBinding is namespaced and can reference a ClusterRole to constrain permissions to the binding's namespace:

    kind: RoleBinding
    metadata:
      name: inventory-reader-binding
      namespace: team-a
    roleRef:
      kind: ClusterRole
      name: inventory-reader

A ClusterRoleBinding binds a ClusterRole at cluster scope. Use it only when explicitly required and reviewed.

| Object | Object scope | Applicable permissions |
| --- | --- | --- |
| Role | Namespace | Resources within that namespace |
| ClusterRole | Cluster | Cluster-scoped resources or narrowly bound |
| RoleBinding | Namespace | Binds a Role or ClusterRole within the binding's namespace |
| ClusterRoleBinding | Cluster | Binds a ClusterRole across the entire cluster |

## 7. Spring Cloud Kubernetes and scope

Discovery can read Services, Endpoints, or EndpointSlices in the current namespace, a fixed namespace, multiple namespaces, or cluster-wide. The broader the scope, the larger the RBAC and cache requirements.

If two namespaces both have an inventory Service, multi-namespace discovery needs namespace metadata so instances are not mixed. The service ID inventory alone is not enough if names are not unique cluster-wide.

ConfigMaps and Secrets are namespaced. The Spring Cloud Kubernetes config integration needs to know where the resources reside. The name order-service-config in team-a is different from the same name in team-b.

Configuration Watcher also needs to watch the right namespace and resources. Watching team-a ConfigMaps does not automatically receive events for team-b ConfigMaps.

LoadBalancer receives service IDs from discovery or uses Service DNS. Scope originates from the instance source or DNS, not from LoadBalancer itself. When changing discovery scope, verify caching, namespace metadata, and NetworkPolicies.

## 8. Cross-namespace requests

Cross-namespace access is more than just adding a namespace to a name. Check:

- whether the target resource is namespaced;
- whether the client uses the right API method;
- whether the ServiceAccount has permissions in the target namespace;
- whether NetworkPolicy allows the business traffic path;
- whether DNS or the API endpoint is correct;
- whether data is allowed to cross the boundary;
- whether retries and caches distinguish namespaces.

For example, an application in team-a reading a team-b ConfigMap via the API needs a RoleBinding in team-b for team-a's identity. A Role in team-a is not sufficient.

If merely calling a team-b Service via DNS, API read RBAC may not be needed, yet NetworkPolicy and authentication at the target service are still required.

## 9. Custom Resource Definition

A CRD is cluster-scoped because it defines a resource type across the entire cluster:

    kind: CustomResourceDefinition
    metadata:
      name: widgets.example.io

Custom objects created from the CRD can be Namespaced or Cluster depending on the schema. Clients need the right API path and RBAC for both CRD discovery and instances.

Do not grant CRD modification permissions to an application that only needs to read custom objects. Deleting a CRD can affect all related instances and controllers.

## 10. Namespace and cleanup

Namespace deletion can trigger cleanup of namespaced resources. This is a major difference compared to deleting a single Pod or ConfigMap.

OwnerReferences also have scope rules. Owner and dependent objects must follow the scope relationships allowed by Kubernetes. When a client creates child resources, identify the owner, use the real UID, understand propagation policies, and evaluate the blast radius.

Cluster-scoped operations require a stricter review process than narrow changes within a namespace.

## 11. Diagnosing errors by scope

### NotFound

Check kind, API version, plural resource name, namespace, resource scope, and whether the object was deleted. NotFound caused by calling the wrong scope differs from NotFound because the object genuinely does not exist.

### Forbidden

Check the full identity, Role or ClusterRole, RoleBinding vs. ClusterRoleBinding, binding namespace, resource scope, verb, and apiGroup.

### Empty discovery

Check the discovery namespace, Service selector, Ready endpoints, and list/watch permissions. Empty discovery is not always a client bug; there may simply be no backends in the selected scope.

### ConfigMap or Secret cannot be read

Check the resource namespace, Pod references, config integration scope, ServiceAccount, and get/list/watch permissions.

## 12. Capability matrix by scope

| Use case | Typical scope | Permissions to consider |
| --- | --- | --- |
| Call a Service in the current namespace | Namespaced | API read not necessarily needed if using DNS |
| Discover Services across multiple namespaces | Namespaced in multiple places | get/list/watch per namespace |
| Read the application's ConfigMap | Namespaced | get or list/watch in the target namespace |
| Read Nodes for placement analysis | Cluster-scoped | get/list Node |
| Read CRD definitions | Cluster-scoped | get CRD |
| Read namespaced custom objects | Per CRD scope | Permissions in the instance's namespace |
| Manage Namespaces | Cluster-scoped | create/update/delete Namespace |

Choose the smallest capability. Business applications rarely need cluster-scoped permissions.

## 13. Common misconceptions

**Every resource has a namespace.** Nodes, Namespaces, CRDs, PersistentVolumes, and many other resources are cluster-scoped.

**A ClusterRole always opens up the entire cluster.** A ClusterRole is a cluster-scoped object, but it can be bound within a single namespace by a RoleBinding.

**A Role in team-a can read team-b if the ServiceAccount has the same name.** ServiceAccounts are namespaced; identical names are not the same identity.

**A CRD and its custom objects share the same scope.** The CRD definition is cluster-scoped; instances depend on spec.scope.

**Adding -n to a command moves the resource to that namespace.** -n only specifies the scope of kubectl's request.

**Cluster-wide discovery only requires toggling one property.** You also need API scope, caching, RBAC, metadata handling, and a blast-radius assessment.

**Calling a Service cross-namespace requires a ClusterRole.** Calling via DNS and reading the API are two different things. NetworkPolicy and service authentication may suffice for the call path, whereas API reads require corresponding RBAC.

## 14. Scope distinction checklist

- [ ] Group, version, kind, and plural resource identified.
- [ ] Determined whether the resource is namespaced or cluster-scoped.
- [ ] API path includes or omits namespace matching the scope.
- [ ] kubectl commands use -n where appropriate.
- [ ] Roles and RoleBindings used for narrow permissions.
- [ ] ClusterRoleBinding used only with explicit justification.
- [ ] CRD definition and custom instances evaluated separately.
- [ ] Discovery scope explicitly documented.
- [ ] ConfigMaps and Secrets read from the right namespace.
- [ ] Cross-namespace requests have appropriate RBAC and NetworkPolicies.
- [ ] Runbook documents the blast radius of cluster-scoped operations.

## 15. Self-check for understanding

**Question 1: What is the core difference between namespaced and cluster-scoped?**

A namespaced resource has an identity consisting of namespace and name. A cluster-scoped resource has a cluster-wide unique name and does not take a namespace in the API path.

**Question 2: How do Role and ClusterRole differ?**

A Role is a resource inside a namespace and describes permissions within that namespace's scope. A ClusterRole is a cluster-scoped resource and can describe cluster permissions or be narrowly bound via a RoleBinding.

**Question 3: Can a RoleBinding reference a ClusterRole?**

Yes. When the RoleBinding resides in a namespace, the ClusterRole is applied within that binding's scope and does not turn into a cluster-wide ClusterRoleBinding.

**Question 4: Why do multi-namespace discovery applications need extra care?**

They require broader permissions and caches, and the same service name can appear in multiple namespaces. Without namespace metadata, the client can select the wrong instance.

**Question 5: Are CRDs always namespaced?**

No. The CRD definition is cluster-scoped, while instances can be Namespaced or Cluster according to the CRD schema.

**Question 6: What should be checked on a 403 when reading a team-b resource from a Pod in team-a?**

Check the team-a ServiceAccount identity, Role or ClusterRole, binding in team-b, resource scope, and get/list/watch verbs. A Role only in team-a is usually insufficient.

## Conclusion

Namespaced and cluster-scoped represent two different contracts for identity, API paths, RBAC, and blast radius. Pods, Services, ConfigMaps, Secrets, and Deployments are usually namespaced; Nodes, Namespaces, CRD definitions, and PersistentVolumes are usually cluster-scoped. Custom resources require reading the schema to determine instance scope.

In Spring Cloud Kubernetes, scope directly impacts discovery, ConfigMaps, Secrets, watchers, and load balancing. Identify the scope before writing clients or granting permissions, use RoleBindings whenever possible, keep discovery within necessary namespaces, and expand cluster-wide only with proven justification.
