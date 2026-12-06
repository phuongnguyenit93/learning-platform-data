# Using the Kubernetes Plugin to Observe Entity-Related Workloads

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage brings together the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service developer experience. The Catalog shows which services exist, who owns them, and which systems they depend on; the Kubernetes plugin bridges that information to workloads running in clusters so service owners can observe deployment status directly from the entity page.

The Kubernetes plugin is designed around the needs of service owners. From a Component page, developers can inspect Deployments, ReplicaSets, Pods, Services, Ingresses, Jobs, CronJobs, and health information collected by the backend. The plugin aids fault detection and workload drill-down; it does not replace the Kubernetes Dashboard, `kubectl`, or dedicated observability systems.

This lesson helps learners:

- Install the Kubernetes frontend and backend plugins.
- Connect Backstage to one or more Kubernetes clusters.
- Choose suitable cluster locators and service locators.
- Link Catalog entities to workloads using Kubernetes labels and annotations.
- Use `kubernetes-id`, namespace, label selector, and cluster selector annotations.
- Configure authentication, TLS, and RBAC according to the principle of least privilege.
- Distinguish between server-side and client-side authentication.
- Extend observability with custom resources and dashboard links.
- Diagnose why the Kubernetes tab fails to appear or returns no workloads.

## 2. The Kubernetes Plugin in Backstage Architecture

The Kubernetes feature consists of two collaborating plugins:

| Component | Package | Responsibility |
| --- | --- | --- |
| Frontend | `@backstage/plugin-kubernetes` | Renders the Kubernetes tab and workload info on entity pages |
| Backend | `@backstage/plugin-kubernetes-backend` | Connects to Kubernetes APIs, authenticates, locates clusters, and gathers objects |

The frontend sends requests to the Kubernetes backend. The backend uses a **cluster locator** to find clusters, a **service locator** to identify which clusters apply to the entity, and then queries the Kubernetes API using the declared selectors/namespaces.

~~~mermaid
flowchart TD
  Catalog["Software Catalog<br/>Component + annotations + relations"]
  Frontend["Kubernetes frontend<br/>Entity Kubernetes tab"]
  Backend["Kubernetes backend"]
  ServiceLocator["Service locator<br/>entity -> cluster(s)"]
  ClusterLocator["Cluster locator<br/>cluster config + auth"]
  K8sAPI["Kubernetes API server"]
  Workloads["Deployments / Pods / Services<br/>Ingress / Jobs / other objects"]
  Catalog --> Frontend --> Backend --> ServiceLocator
  ServiceLocator --> ClusterLocator --> K8sAPI --> Workloads
  Workloads --> Backend --> Frontend
~~~

Two questions must be solved independently:

1. **Which clusters can Backstage connect to?** This is the responsibility of the cluster locator.
2. **Which cluster does this entity run on, and which objects belong to it?** This is the responsibility of the service locator combined with annotations/label selectors and Catalog relations.

Connecting to a cluster does not guarantee every entity will automatically discover its workloads. Nor is setting the right annotation sufficient if the backend lacks a network route, credentials, or RBAC permissions to call the Kubernetes API.

## 3. Installing Frontend and Backend

### 3.1. Frontend Plugin

From the Backstage root directory:

~~~sh
yarn --cwd packages/app add @backstage/plugin-kubernetes
~~~

With the new frontend system, the plugin is automatically discovered via feature discovery and adds the Kubernetes tab to entity pages when the entity has Kubernetes data. Apps using the legacy frontend system need to register routes/components following that version's instructions.

You can restrict which entities display the Kubernetes tab:

~~~yaml
app:
  extensions:
    - entity-content:kubernetes/kubernetes:
        config:
          filter:
            metadata.annotations.backstage.io/kubernetes-id:
              $exists: true
~~~

This filter only controls which entities show the extension. It does not grant Kubernetes access and does not replace cluster RBAC.

### 3.2. Backend Plugin

~~~sh
yarn --cwd packages/backend add @backstage/plugin-kubernetes-backend
~~~

Register it in `packages/backend/src/index.ts`:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
// Other backend plugins
backend.add(import('@backstage/plugin-kubernetes-backend'));
backend.start();
~~~

Both frontend and backend must be installed. With only the frontend, the tab may appear, but it cannot fetch data from the Kubernetes API.

## 4. Linking Workloads to a Catalog Entity

The Kubernetes plugin does not infer which Deployment belongs to a Component solely from the application name. You must establish a stable linking convention between Catalog entity metadata and labels on Kubernetes objects.

Two primary approaches:

- Use the `backstage.io/kubernetes-id` annotation on the entity and a label with the same name on Kubernetes objects.
- Use the `backstage.io/kubernetes-label-selector` annotation to specify a Kubernetes label selector query.

The label selector takes precedence over the ID annotation/service ID. If a selector is declared, the plugin uses that selector to find objects.

### 4.1. Using `kubernetes-id`

Example `payments-api` entity:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  title: Payments API
  description: API for payment transaction processing
  annotations:
    backstage.io/kubernetes-id: payments-api
    backstage.io/kubernetes-namespace: commerce-prod
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
~~~

Kubernetes objects must carry a label with the matching value:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: commerce-prod
  labels:
    app: payments-api
    backstage.io/kubernetes-id: payments-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
        backstage.io/kubernetes-id: payments-api
    spec:
      containers:
        - name: payments-api
          image: ghcr.io/acme/payments-api:1.8.0
          ports:
            - containerPort: 8080
~~~

Other related objects such as Services, Ingresses, ReplicaSets, Pods, HPAs, and Jobs also need matching labels. Labels must be applied consistently to object metadata; Pods usually inherit them from the template inside a Deployment, StatefulSet, or DaemonSet.

### 4.2. Namespace Annotation

`backstage.io/kubernetes-namespace` restricts the namespace the plugin searches for workloads:

~~~yaml
metadata:
  annotations:
    backstage.io/kubernetes-id: payments-api
    backstage.io/kubernetes-namespace: commerce-prod
~~~

The namespace in the annotation is a Kubernetes namespace, not a Catalog namespace. For example, an entity might have Catalog namespace `commerce` while its workload runs in Kubernetes namespace `commerce-prod`. In multi-team environments, always declare the namespace explicitly to avoid label collisions and narrow the search scope.

### 4.3. Custom Label Selector

When a service has multiple workloads or must match multiple labels, declare a selector:

~~~yaml
metadata:
  annotations:
    backstage.io/kubernetes-label-selector: 'app=payments-api,environment=production'
    backstage.io/kubernetes-namespace: commerce-prod
~~~

Kubernetes resource:

~~~yaml
metadata:
  labels:
    app: payments-api
    environment: production
    component: payment-processing
~~~

The selector uses Kubernetes label selector syntax, equivalent to:

~~~sh
kubectl get pods -n commerce-prod --selector='app=payments-api,environment=production'
~~~

Expressions like `app in (payments-api,payments-worker)`, `environment=production`, or `tier!=batch` can be used. Test selectors with `kubectl` before putting them into `catalog-info.yaml`.

When an entity has both `backstage.io/kubernetes-id` and `backstage.io/kubernetes-label-selector`, the selector takes precedence. Do not assume the plugin combines both conditions with an AND.

### 4.4. Cluster Selection Annotation

`backstage.io/kubernetes-cluster` applies only when `serviceLocatorMethod` is `singleTenant`:

~~~yaml
metadata:
  annotations:
    backstage.io/kubernetes-id: payments-api
    backstage.io/kubernetes-cluster: prod-asia
~~~

The value `prod-asia` must match the cluster's `name` in the configuration or cluster supplier. If omitted, the default behavior of `singleTenant` searches across all configured clusters.

## 5. Choosing a Service Locator

`kubernetes.serviceLocatorMethod` determines how Backstage identifies which cluster an entity runs on:

| Locator | Assumption | Best suited for |
| --- | --- | --- |
| `multiTenant` | Every Component may run across all declared clusters | Services deployed across multiple regions/environments |
| `singleTenant` | Each Component runs on one cluster from the list | Each service is tied to a specific cluster |
| `catalogRelation` | Component runs on the cluster Resource it depends on | Clusters are managed as entities in the Catalog |

### 5.1. Multi-tenant

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: 'multiTenant'
~~~

The backend treats all supplied clusters as places where the entity might run, then searches each cluster for objects matching the selector/namespace.

### 5.2. Single-tenant

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: 'singleTenant'
~~~

Each entity is bound to a single cluster via the `backstage.io/kubernetes-cluster` annotation. This limits searches to that specific cluster.

### 5.3. Catalog Relation

With `catalogRelation`, clusters are modeled as Resources in the Catalog. The Component declares `dependsOn` pointing to the corresponding Resource:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: prod-asia
  namespace: commerce
  description: Kubernetes production cluster for Commerce
  annotations:
    kubernetes.io/api-server: 'https://k8s-prod-asia.example.com'
    kubernetes.io/api-server-certificate-authority: '<base64-encoded-PEM-CA-bundle>'
    kubernetes.io/auth-provider: 'oidc'
    kubernetes.io/oidc-token-provider: 'microsoft'
spec:
  type: kubernetes-cluster
  owner: group:platform-engineering
~~~

Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  annotations:
    backstage.io/kubernetes-id: payments-api
    backstage.io/kubernetes-namespace: commerce-prod
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
  dependsOn:
    - resource:commerce/prod-asia
~~~

The cluster Resource must have `spec.type: kubernetes-cluster` and the annotations required for the backend to connect. `dependsOn` uses a full entity reference when the Resource is not in the `default` namespace.

The `catalog` cluster locator can be paired with automated cluster ingestion pipelines such as a GKE Entity Provider or AWS EKS cluster processor.

## 6. Configuring a Cluster Locator

`kubernetes.clusterLocatorMethods` specifies where cluster configurations come from:

- `config`: reads the cluster list from `app-config.yaml`.
- `catalog`: reads `kubernetes-cluster` Resources from the Catalog.
- `gke`: discovers GKE clusters in a Google Cloud project.
- `localKubectlProxy`: uses a local `kubectl proxy` process, for development only.
- Custom `KubernetesClustersSupplier`: integrates a custom cluster inventory source.

### 6.1. Config Locator

Development example with a local cluster:

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: 'multiTenant'
  clusterLocatorMethods:
    - type: 'config'
      clusters:
        - name: minikube
          title: Local Minikube
          url: https://127.0.0.1:8443
          authProvider: 'serviceAccount'
          serviceAccountToken: ${K8S_MINIKUBE_TOKEN}
          caData: ${K8S_MINIKUBE_CA_DATA}
          skipTLSVerify: false
          skipMetricsLookup: true
~~~

This is an illustrative configuration. API server URLs, CA data, and tokens must come from an actual cluster. In production, avoid long-lived static tokens without proper rotation procedures; prefer provider/workload identities and scoped RBAC.

| Field | Meaning |
| --- | --- |
| `name` | Unique name in the cluster list |
| `title` | User-friendly display name |
| `url` | Base URL of the Kubernetes control plane |
| `authProvider` | Authentication strategy for the cluster |
| `caData` | Base64-encoded PEM CA certificate bundle |
| `caFile` | Path to a CA file on the host running Backstage |
| `skipTLSVerify` | Skips TLS verification; defaults to `false` |
| `skipMetricsLookup` | Skips Pod CPU/memory metrics lookup; defaults to `false` |
| `dashboardUrl` | External dashboard URL, if needed |
| `customResources` | Additional CRDs to query for the cluster |

If cluster configurations in `app-config.yaml` change, the backend must be restarted to reload the config locator list.

### 6.2. Catalog Locator

The Catalog locator looks for Resources with `spec.type: kubernetes-cluster`. The Resource needs:

- `kubernetes.io/api-server`: API server URL.
- `kubernetes.io/api-server-certificate-authority`: base64-encoded PEM CA bundle.
- `kubernetes.io/auth-provider`: provider used for authentication.

The Catalog locator only forwards `kubernetes.io/*` annotations into auth metadata; it does not allow storing `serviceAccountToken` or sensitive credentials on the entity.

Catalog-sourced API server URLs must use HTTPS and must not point to private, link-local, loopback, or cloud metadata addresses. This protects the backend against dangerous URLs/SSRF. `dangerouslyAllowClusterUrls` should only be used for trusted local hosts in development environments; do not enable it broadly in production.

### 6.3. GKE Locator

~~~yaml
kubernetes:
  clusterLocatorMethods:
    - type: 'gke'
      projectId: 'commerce-platform'
      region: 'asia-southeast1'
      authProvider: 'googleServiceAccount'
      skipTLSVerify: false
      skipMetricsLookup: false
      exposeDashboard: true
~~~

`region` can be omitted to discover all regions in the project. The default `authProvider` uses the signed-in user's Google OAuth token; `googleServiceAccount` uses the backend's Application Default Credentials. Use workload identity or runtime service accounts when possible, and avoid committing service account JSON keys.

### 6.4. Local kubectl Proxy

`localKubectlProxy` assumes a `kubectl proxy` process is running on the default port 8001. This method is for local development only, never for production.

### 6.5. Continuing When a Cluster Locator Fails

~~~yaml
kubernetes:
  clusterLocatorContinueOnError: true
~~~

The default is `false`: a failing cluster locator can fail the entire cluster lookup request. When `true`, the backend logs the failing locator's error and continues returning clusters from the remaining locators. Use when partial results are acceptable and errors are monitored.

## 7. Authentication: Backend Permissions or Per-User Permissions?

The Kubernetes plugin's authentication providers are a separate mechanism from Backstage application login auth providers. There are two strategy groups.

### 7.1. Server-side Providers

Server-side providers include `aws`, `azure`, `googleServiceAccount`, `localKubectlProxy`, and `serviceAccount`.

The backend uses application credentials to call the Kubernetes API. Consequently, every user signed into Backstage—including guest users if guest access is enabled—sees the same scope of data that the backend credential is allowed to read.

This model fits when using a tightly scoped read-only service identity to give developers a shared operational view. The main risk: if the backend service account has broad permissions, all portal users can indirectly see that data. The backend identity's RBAC must be constrained to the data access policy intended for portal users.

### 7.2. Client-side Providers

Client-side providers include `aks`, `google`, and `oidc`. Each user authenticates to the cluster with their own credentials and can only view objects allowed by their Kubernetes RBAC. If a user is not authorized on the cluster, the cluster may still appear without returning resources and may report 401/403.

This model fits when developers have individual identities in AKS/GKE/OIDC or when workload visibility varies by user, team, or cluster.

| Criterion | Server-side | Client-side |
| --- | --- | --- |
| Credentials | Backend service identity | User identity |
| Kubernetes permissions | Shared across portal users | Per signed-in user |
| Secret management | Centralized on the backend | Follows each user's auth flow |
| User experience | Fewer auth prompts for developers | May require signing in/authorizing with the cluster |
| Risk | Over-privileged backend exposes data to many users | Higher complexity for SSO, tokens, and user RBAC |

Do not choose server-side solely for quick setup. Determine clearly which users are allowed to view logs, ConfigMaps, namespaces, and workloads before issuing backend credentials.

## 8. Least-Privilege RBAC for Observing Workloads

The Kubernetes backend needs read permissions for the resources the plugin queries. You can organize a ClusterRole by API group for easier review:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: backstage-kubernetes-read-only
rules:
  - apiGroups: ['']
    resources:
      - pods
      - pods/log
      - services
      - configmaps
      - limitranges
      - resourcequotas
    verbs: ['get', 'list', 'watch']
  - apiGroups: ['apps']
    resources:
      - deployments
      - replicasets
      - statefulsets
      - daemonsets
    verbs: ['get', 'list', 'watch']
  - apiGroups: ['batch']
    resources:
      - jobs
      - cronjobs
    verbs: ['get', 'list', 'watch']
  - apiGroups: ['networking.k8s.io']
    resources:
      - ingresses
    verbs: ['get', 'list', 'watch']
  - apiGroups: ['autoscaling']
    resources:
      - horizontalpodautoscalers
    verbs: ['get', 'list', 'watch']
  - apiGroups: ['metrics.k8s.io']
    resources:
      - pods
    verbs: ['get', 'list']
~~~

Bind the ClusterRole to the service account:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: backstage-kubernetes-read-only
subjects:
  - kind: ServiceAccount
    name: backstage-kubernetes
    namespace: backstage
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: backstage-kubernetes-read-only
~~~

If CPU/memory metrics are not used, omit the `metrics.k8s.io` rule and set `skipMetricsLookup: true`. Actual API groups and resources must match what your plugin and cluster version query.

Do not grant `create`, `update`, `patch`, or `delete` if only observation is required. Do not grant read access to `secrets` by default; the Kubernetes plugin only fetches Secrets when explicitly configured, and Secrets often contain sensitive credentials.

The `frontend.podDelete.enabled` option can expose Pod deletion actions, but it is disabled by default. Enable it only if your organization has an approved workflow, users are explicitly authorized, and RBAC grants appropriate delete permissions. For workload observation, keep deletion disabled.

## 9. Metrics, Custom Resources, and Dashboard Links

### 9.1. CPU and Memory Metrics

The plugin can query Pod metrics if the cluster provides the Metrics API. The backend identity needs read permission on `pods` in the `metrics.k8s.io` API group. If Metrics Server/API is unavailable or you prefer not to query metrics, set `skipMetricsLookup: true`.

### 9.2. Custom Resources

The plugin can be configured to fetch Custom Resource Definitions. Example for tracking Argo Rollouts:

~~~yaml
kubernetes:
  customResources:
    - group: 'argoproj.io'
      apiVersion: 'v1alpha1'
      plural: 'rollouts'
~~~

Per-cluster configuration is also supported. Cluster-level config can override the top-level `kubernetes.customResources`. The API group, version, and plural must match the installed CRD; the identity also needs corresponding `get`/`list`/`watch` permissions.

### 9.3. Dashboard Links

You can configure a dashboard app to generate links that open objects in a Kubernetes management UI. Supported values include `aks`, `eks`, `gke`, `headlamp`, `openshift`, `rancher`, and `standard`. Not every formatter is fully implemented in every version.

For example, GKE requires `projectId`, `region`, and `clusterName` in `dashboardParameters`; the GKE locator can populate these automatically when `exposeDashboard` is enabled.

A dashboard link is a shortcut to another operational tool, not proof that the user has permissions in that dashboard. Dashboard access remains controlled by the target system.

## 10. Proxy and Multiple Clusters

The Kubernetes backend provides a proxy API at `/api/kubernetes/proxy`. Proxy middleware is cached per cluster to avoid recreating instances on every request:

~~~yaml
kubernetes:
  proxy:
    middlewareCache:
      maxSize: 100
      ttl:
        milliseconds: 60000
~~~

By default, the cache holds up to 100 middleware instances with a TTL of 60,000 milliseconds. Clusters sourced from `app-config.yaml` are loaded at backend startup; changing them requires a backend restart. Dynamic cluster sources like the Catalog can update when the supplier returns new details.

With multiple clusters, assign unique, recognizable names such as `dev-asia`, `staging-eu`, `prod-asia`. Choose a locator matching your deployment topology; avoid querying every cluster if each Component runs on only one cluster.

## 11. End-to-End Example: Payments API on a Production Cluster

Suppose Component `payments-api` runs in namespace `commerce-prod` on cluster `prod-asia`.

### 11.1. Kubernetes Deployment and Service

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: commerce-prod
  labels:
    app: payments-api
    environment: production
    backstage.io/kubernetes-id: payments-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
        environment: production
        backstage.io/kubernetes-id: payments-api
    spec:
      containers:
        - name: payments-api
          image: ghcr.io/acme/payments-api:1.8.0
          ports:
            - name: http
              containerPort: 8080
~~~

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: payments-api
  namespace: commerce-prod
  labels:
    app: payments-api
    environment: production
    backstage.io/kubernetes-id: payments-api
spec:
  selector:
    app: payments-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

### 11.2. Catalog Entity

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  title: Payments API
  description: API for payment transaction processing
  annotations:
    backstage.io/kubernetes-id: payments-api
    backstage.io/kubernetes-namespace: commerce-prod
    backstage.io/kubernetes-cluster: prod-asia
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
~~~

### 11.3. Cluster Config

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: 'singleTenant'
  clusterLocatorMethods:
    - type: 'config'
      clusters:
        - name: prod-asia
          title: Commerce Production - Asia
          url: https://k8s-prod-asia.example.com
          authProvider: 'oidc'
          oidcTokenProvider: microsoft
          caData: ${K8S_PROD_ASIA_CA_DATA}
          skipTLSVerify: false
          skipMetricsLookup: false
~~~

After installing the plugins, configuring the cluster, granting permissions, and ingesting the entity:

1. Open Catalog entity `component:commerce/payments-api`.
2. The Kubernetes tab appears once the plugin finds Kubernetes data for the entity.
3. The plugin targets cluster `prod-asia` as resolved by the `singleTenant` locator.
4. The backend uses `backstage.io/kubernetes-id` and the namespace to query resources.
5. Deployments, Services, ReplicaSets, and Pods carrying matching labels are associated with the Component.
6. Users view workload statuses, errors, and drill-down details based on what their identity is permitted to read.

## 12. Troubleshooting

### 12.1. Kubernetes Tab Does Not Appear

Check the frontend package, backend package, entity annotations, extension entity filter, and cluster locator.

### 12.2. Tab Appears but Shows No Resources

- Does `backstage.io/kubernetes-id` match the label on Kubernetes objects?
- Is `backstage.io/kubernetes-label-selector` overriding the ID selector?
- Is the namespace annotation set to the right Kubernetes namespace?
- Did the cluster locator/service locator select the right cluster?
- Do the resources actually exist in the cluster?
- Does the backend identity have `get`, `list`, `watch` permissions on the objects?
- Are the API server URL, CA, and authentication valid?

### 12.3. Testing Selectors with `kubectl`

~~~sh
kubectl get deployments,pods,services -n commerce-prod --selector='app=payments-api,environment=production'
~~~

If this command returns no objects, fix the labels or selector before debugging Backstage. If `kubectl` returns objects but the plugin does not, inspect namespace, cluster locator, RBAC, and backend logs.

### 12.4. Testing the Kubernetes Backend API

You can test the backend endpoint via the Kubernetes plugin's route:

~~~sh
curl --request POST 'http://localhost:7007/api/kubernetes/services/payments-api' \
  --header 'Content-Type: application/json' \
  --data '{
    "entity": {
      "metadata": {
        "name": "payments-api",
        "namespace": "commerce"
      }
    }
  }'
~~~

The path and port must match your application's backend URL. A successful response includes `items`, cluster name, resource lists, and `errors`. If `items` is empty, recheck the selector, namespace, and cluster locator. If `errors` is populated, use the error details to inspect permissions, TLS, or authentication.

### 12.5. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| 401 from Kubernetes API | Expired token or unconfigured provider | Check OIDC/provider and token flow |
| 403 Forbidden | Kubernetes RBAC missing permissions | Grant proper `get`/`list`/`watch` on needed resources |
| x509 certificate error | Wrong CA bundle or mismatched API server cert | Update `caData`/`caFile`; keep TLS verification enabled |
| Cluster does not appear | Cluster locator did not find it or Catalog Resource missing annotations | Check locator, Resource type, and metadata |
| One failing locator breaks entire cluster list | `clusterLocatorContinueOnError` defaults to `false` | Consider setting `true` if partial results are acceptable |
| Tab has no workloads | Label mismatch or wrong namespace | Compare Catalog annotations with object labels |
| Workloads in another cluster missing | Wrong `serviceLocatorMethod` or cluster annotation | Check `multiTenant`/`singleTenant`/`catalogRelation` |
| CPU/memory metrics missing | Metrics API disabled or missing RBAC | Check Metrics Server and `metrics.k8s.io` permissions, or skip metrics |
| GKE cluster not found | Incorrect project/region/credentials | Check GKE locator and Google credentials |
| Local proxy fails to connect | `kubectl proxy` not running on port 8001 | Start the proxy for local development |
| Catalog cluster ignored | Non-HTTPS URL or blocked as private/loopback | Use appropriate locator; allowlist local hosts only in dev |

## 13. Hands-On Exercise

**Scenario:** Platform Engineering manages two clusters, `staging-asia` and `prod-asia`. Component `payments-api` runs on both clusters, while `batch-reconciler` runs only on production. Developers need to view Deployments, Pods, Services, and HPAs from the Catalog entity.

**Requirements:**

1. Install the Kubernetes frontend and backend plugins.
2. Configure both clusters using the config locator with TLS verification enabled.
3. Choose `multiTenant` for `payments-api` and explain why `batch-reconciler` may need `singleTenant` or `catalogRelation`.
4. Add `kubernetes-id` and namespace to the Catalog entities.
5. Add matching labels to Deployments, Pod templates, Services, and HPAs.
6. Create an entity using a custom label selector with `environment=production`.
7. Configure an appropriate auth provider; distinguish between server-side and client-side access.
8. Create a ClusterRole/Binding granting read-only access solely to required resources.
9. Enable metrics when the cluster has the Metrics API and appropriate RBAC.
10. Add the Argo Rollouts custom resource if the cluster has the CRD installed.
11. Verify data via the Kubernetes tab and the backend API.
12. Simulate a wrong selector, missing RBAC, and invalid CA to practice troubleshooting.

**Completion criteria:** each entity displays only workloads belonging to its declared service, namespace, and cluster; backend or user permissions are properly scoped; TLS verification is enabled; no credentials are stored in Catalog annotations; and learners can explain how to diagnose missing resources.

## 14. Pre-Production Checklist

- [ ] Frontend and backend Kubernetes plugins are installed.
- [ ] Cluster locator connects only to approved clusters.
- [ ] Service locator accurately reflects deployment topology.
- [ ] Entities have a valid `kubernetes-id` or label selector.
- [ ] Namespace and cluster selectors are declared properly when needed.
- [ ] Kubernetes objects carry labels consistent with Catalog entities.
- [ ] `dependsOn` is accurate if using `catalogRelation`.
- [ ] API server URLs and CAs are verified.
- [ ] `skipTLSVerify` remains `false` in production.
- [ ] Credentials live in a secret manager or workload identity, not in Catalog annotations.
- [ ] Authentication model is appropriate: shared server-side access vs. per-user client-side access.
- [ ] RBAC grants only required permissions; no write/delete access for observation.
- [ ] Secret objects and Pod deletion are disabled unless there is a clear requirement and policy.
- [ ] Metrics API and metrics permissions are configured when needed.
- [ ] Custom resources declare exact group/version/plural and matching RBAC.
- [ ] Cluster locator errors, proxy cache, and logs are monitored.
- [ ] Runbook exists for troubleshooting selectors, RBAC, auth, and TLS.

## 15. Key Takeaways

The Kubernetes plugin connects **Catalog entities** to running workloads via cluster locators, service locators, and Kubernetes labels/annotations. `backstage.io/kubernetes-id` is the common linking mechanism; `backstage.io/kubernetes-label-selector` offers more flexible queries and takes precedence when both are present. The cluster locator defines which clusters the backend can reach; the service locator determines which clusters to search for an entity. Authentication and RBAC govern what data is actually readable: server-side shares the backend's permissions, while client-side enforces per-user permissions. For DEVOPS_BACKSTAGE, consistent labeling, enabled TLS, secure credentials, and read-only RBAC give service owners workload visibility directly from the Catalog while preserving Kubernetes security boundaries.

## References

- [Backstage — Kubernetes Overview](https://backstage.io/docs/features/kubernetes/)
- [Backstage — Kubernetes Installation](https://backstage.io/docs/features/kubernetes/installation/)
- [Backstage — Configuring Kubernetes Integration](https://backstage.io/docs/features/kubernetes/configuration/)
- [Backstage — Kubernetes Authentication](https://backstage.io/docs/features/kubernetes/authentication/)
- [Backstage — Kubernetes Troubleshooting](https://backstage.io/docs/features/kubernetes/troubleshooting/)
- [Backstage — Kubernetes Backend API Reference](https://backstage.io/api/stable/modules/_backstage_plugin-kubernetes-backend.html)
