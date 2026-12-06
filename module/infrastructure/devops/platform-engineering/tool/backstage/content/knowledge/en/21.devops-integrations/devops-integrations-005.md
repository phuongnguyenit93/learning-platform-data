# Restricting Accessible Clusters, Namespaces, and Kubernetes Data

## Learning Objectives

After completing this lesson, you will be able to:

- Explain how the Kubernetes plugin connects to clusters and locates resources for a Catalog entity.
- Distinguish between a cluster locator and a service locator.
- Choose `singleTenant` or `catalogRelation` to restrict which clusters a Component is queried against.
- Use annotations and label selectors to associate Kubernetes workloads with a Component.
- Restrict namespaces using Kubernetes RBAC, Roles, and RoleBindings.
- Choose server-side or client-side authentication appropriate for your user model.
- Combine the Kubernetes Permission Framework with cluster RBAC.
- Restrict object types, custom resources, metrics, and proxy access.
- Verify permissions with `kubectl auth can-i` and test using multiple identities.

## 1. Why Must Kubernetes Data Be Restricted in Backstage?

The Kubernetes plugin lets service owners inspect the state of Deployments, Pods, Services, Ingresses, Jobs, and related resources directly on the Catalog entity page. Developers can spot failing Pods, check replica counts, or view operational details without constantly switching between Backstage and a Kubernetes dashboard.

However, a single cluster can host workloads belonging to many different teams. If Backstage uses a credential with cluster-wide read access, any user allowed to open the Kubernetes view in Backstage could see everything that service account can read. That data might include workload names, configurations, logs, or production environment details.

In the **DEVOPS_BACKSTAGE** module, access scope must be designed around three questions:

1. Which clusters is Backstage allowed to connect to?
2. On which clusters and namespaces may a given Component be queried?
3. Which identities are allowed to read which resource types?

These three questions belong to distinct configuration layers. The cluster locator defines the list of clusters; the service locator and Catalog metadata link Components to clusters; and Kubernetes RBAC together with the Backstage Permission Framework enforce read access.

## 2. Kubernetes Access Architecture

Backstage's Kubernetes integration consists of a frontend plugin and a backend plugin:

- **`@backstage/plugin-kubernetes`** renders Kubernetes information on entity pages.
- **`@backstage/plugin-kubernetes-backend`** connects to the Kubernetes API, retrieves resources, and returns data to the frontend.

The frontend never holds Kubernetes service account tokens. The backend creates Kubernetes clients based on the configured cluster locators and auth providers.

~~~mermaid
flowchart TD
    DEV[Developer] --> UI[Backstage Entity Page]
    UI --> KP[Kubernetes Frontend Plugin]
    KP --> BP[Kubernetes Backend]
    BP --> PERM[Backstage Permission Framework]
    PERM -->|Allowed| LOC[Cluster + Service Locator]
    PERM -->|Denied| NO[403 / Access denied]
    LOC --> AUTH[Kubernetes Auth Provider]
    AUTH --> RBAC[Kubernetes API Server + RBAC]
    RBAC -->|Allowed resources| DATA[Pods, Deployments, Services, Metrics]
    RBAC -->|Forbidden| ERR[Forbidden response]
    DATA --> BP
    ERR --> BP
    BP --> UI
~~~

The backend plugin holds credentials and issues requests to the API server. The Kubernetes API server remains the authority deciding whether a service account or user is permitted to `get`, `list`, or `watch` resources. [Kubernetes Overview](https://backstage.io/docs/features/kubernetes/)

## 3. Installing the Kubernetes Plugin

In your Backstage repository, install the frontend and backend plugins:

~~~bash
yarn --cwd packages/app add @backstage/plugin-kubernetes
yarn --cwd packages/backend add @backstage/plugin-kubernetes-backend
~~~

Register the backend plugin in `packages/backend/src/index.ts`:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

// Other backend plugins
backend.add(import('@backstage/plugin-kubernetes-backend'));

backend.start();
~~~

The frontend plugin is automatically discovered by default feature discovery in modern Backstage apps. It displays the Kubernetes tab on entity pages when the entity has relevant Kubernetes data. In customized frontend setups, confirm that the Kubernetes entity content extension is registered and its filter does not exclude Components that should appear. [Kubernetes Installation](https://backstage.io/docs/features/kubernetes/installation/)

## 4. Distinguishing Cluster Locator and Service Locator

These two settings have similar names but solve different problems:

| Setting | Question | Example |
| --- | --- | --- |
| `clusterLocatorMethods` | Which clusters does Backstage know about and where does it get connection details? | Staging and production clusters |
| `serviceLocatorMethod` | On which of the known clusters does the current Component run? | `orders-api` runs only on the production cluster |

### 4.1. Cluster Locator

Supported cluster locators include:

- `config`: reads the cluster list from `app-config.yaml`.
- `catalog`: reads Catalog Resources with `spec.type` set to `kubernetes-cluster`.
- `gke`: discovers clusters in a Google Cloud project.
- `localKubectlProxy`: uses a local `kubectl proxy`, suitable for development only.
- Custom `KubernetesClustersSupplier`: fetches clusters from an organization-specific source.

Example explicitly declaring two clusters via the `config` locator:

~~~yaml
kubernetes:
  clusterLocatorMethods:
    - type: config
      clusters:
        - name: staging-vn
          title: Staging Vietnam
          url: ${K8S_STAGING_API_SERVER}
          authProvider: serviceAccount
          serviceAccountToken: ${K8S_STAGING_TOKEN}
          caData: ${K8S_STAGING_CA_DATA}
          skipTLSVerify: false
          skipMetricsLookup: true

        - name: production-vn
          title: Production Vietnam
          url: ${K8S_PRODUCTION_API_SERVER}
          authProvider: serviceAccount
          serviceAccountToken: ${K8S_PRODUCTION_TOKEN}
          caData: ${K8S_PRODUCTION_CA_DATA}
          skipTLSVerify: false
          skipMetricsLookup: true
~~~

`name` must be unique in the cluster list. `url` is the Kubernetes API server endpoint; `caData` is the base64-encoded CA bundle used to verify TLS certificates. `skipTLSVerify: false` keeps TLS verification enabled. Never set `skipTLSVerify: true` as a quick workaround for certificate errors in production.

Do not store real tokens in Git or Catalog annotations. Supply credentials via a secret manager or protected environment variables. Static `serviceAccountToken` values require rotation procedures; Backstage docs advise against static tokens in production unless an effective rotation mechanism is in place. If Backstage runs in-cluster using in-cluster identity, you can configure `serviceAccount` without supplying a static token.

### 4.2. Catalog Cluster Locator

With the Catalog locator, clusters are described as Resource entities:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: production-vn
  description: Kubernetes production cluster in Vietnam
  annotations:
    kubernetes.io/api-server: https://k8s-api.example.com
    kubernetes.io/api-server-certificate-authority: ${BASE64_CA_BUNDLE}
    kubernetes.io/auth-provider: oidc
    kubernetes.io/oidc-token-provider: microsoft
spec:
  type: kubernetes-cluster
  owner: group:default/platform-engineering
~~~

Register the locator:

~~~yaml
kubernetes:
  clusterLocatorMethods:
    - type: catalog
~~~

The Catalog locator requires the API server, CA, and auth provider annotations. Never place Kubernetes service account tokens in a Catalog entity: entities can be read through the Catalog API, which would leak the token. The Catalog locator does not support the `serviceAccount` auth strategy from entity annotations.

Cluster API server URLs sourced from the Catalog also undergo safety validation: by default they must use HTTPS and cannot target private, link-local, loopback, or cloud metadata addresses. Options like `dangerouslyAllowClusterUrls` and `dangerouslyAllowSkipTLSVerify` should only be considered in controlled development environments, not as a way to expand cluster scope arbitrarily. [Configuring Kubernetes Integration](https://backstage.io/docs/features/kubernetes/configuration/)

## 5. Choosing a Service Locator to Restrict Clusters per Component

`serviceLocatorMethod` determines which clusters are queried when the backend looks up Kubernetes resources for an entity.

| Service locator | Behavior | When appropriate |
| --- | --- | --- |
| `multiTenant` | Assumes every Component runs on every configured cluster | Demos or setups where every service truly deploys to every cluster |
| `singleTenant` | Component runs on a single specified cluster | Each service has a clear target cluster |
| `catalogRelation` | Component runs on the clusters the entity has a dependency relation with | When managing clusters via Catalog Resources and `dependsOn` |

Do not choose `multiTenant` merely for simplicity. When Backstage connects to multiple clusters owned by multiple teams, `multiTenant` makes the plugin attempt lookups for every Component across every cluster and widens the data scope that must be controlled.

### 5.1. Single Tenant

Configuration:

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: singleTenant
  clusterLocatorMethods:
    - type: config
      clusters:
        - name: staging-vn
          url: ${K8S_STAGING_API_SERVER}
          authProvider: serviceAccount
          serviceAccountToken: ${K8S_STAGING_TOKEN}
          caData: ${K8S_STAGING_CA_DATA}
        - name: production-vn
          url: ${K8S_PRODUCTION_API_SERVER}
          authProvider: serviceAccount
          serviceAccountToken: ${K8S_PRODUCTION_TOKEN}
          caData: ${K8S_PRODUCTION_CA_DATA}
~~~

The Component must specify the cluster:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  annotations:
    backstage.io/kubernetes-cluster: production-vn
    backstage.io/kubernetes-namespace: payments
    backstage.io/kubernetes-id: orders-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
~~~

`backstage.io/kubernetes-cluster` is used only with `singleTenant`. If omitted, the plugin may query across all configured clusters. Therefore, in models requiring cluster restriction, require this annotation and validate Catalog metadata before onboarding entities to the portal.

### 5.2. Catalog Relation

With `catalogRelation`, a Component declares a `dependsOn` relationship to a Resource representing the cluster:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: production-vn
  annotations:
    kubernetes.io/api-server: https://k8s-api.example.com
    kubernetes.io/api-server-certificate-authority: ${BASE64_CA_BUNDLE}
    kubernetes.io/auth-provider: oidc
    kubernetes.io/oidc-token-provider: microsoft
spec:
  type: kubernetes-cluster
  owner: group:default/platform-engineering
~~~

Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  annotations:
    backstage.io/kubernetes-id: orders-api
    backstage.io/kubernetes-namespace: payments
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
  dependsOn:
    - resource:default/production-vn
~~~

Configuration:

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: catalogRelation
  clusterLocatorMethods:
    - type: catalog
~~~

Backstage only queries clusters expressed through Catalog relations. This fits setups where the Platform team centrally manages cluster Resources while service teams declare dependencies in the Catalog. The `dependsOn` relation must use the exact namespace and entity reference; if the relation is missing or the Resource is not recognized as `kubernetes-cluster`, the Kubernetes tab may return no data.

## 6. Restricting Namespaces and Matching Workloads to Entities

Three annotations are commonly used:

| Annotation | Effect |
| --- | --- |
| `backstage.io/kubernetes-id` | Identifies workloads linked to the Catalog entity |
| `backstage.io/kubernetes-namespace` | Restricts resource queries to the specified namespace; if omitted, the plugin uses default namespace behavior |
| `backstage.io/kubernetes-label-selector` | Uses a Kubernetes label selector to locate related workloads |

Example:

~~~yaml
metadata:
  name: orders-api
  annotations:
    backstage.io/kubernetes-id: orders-api
    backstage.io/kubernetes-namespace: payments
    backstage.io/kubernetes-label-selector: app=orders-api,environment=production
~~~

Kubernetes objects must carry matching labels:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: payments
  labels:
    app: orders-api
    environment: production
    backstage.io/kubernetes-id: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        environment: production
        backstage.io/kubernetes-id: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.internal/orders-api:1.0.0
~~~

The label selector takes precedence over the ID annotation/service ID when the plugin searches for workloads. Keep labels consistent across related resources such as Deployments, Pods, Services, and Ingresses.

**Security note:** namespace annotations and label selectors are query-routing metadata. They do not grant user permissions and cannot bypass Kubernetes API server RBAC. If an annotation points to another namespace, the request must still be rejected by the API server if the credential lacks access to that namespace.

## 7. Restricting Read Access with Kubernetes RBAC

Backstage docs currently describe the Kubernetes plugin's RBAC as cluster-wide read-only with `get`, `list`, and `watch` permissions on the object types the plugin needs. While that provides a baseline for the plugin to work, many organizations require a tighter scope.

Kubernetes allows creating a shared ClusterRole defining a common permission set and then binding it with separate RoleBindings per namespace. A RoleBinding restricts the ClusterRole's permissions to the namespace named in the RoleBinding's metadata. Do not create a ClusterRoleBinding when the goal is namespace restriction, because a ClusterRoleBinding grants permissions cluster-wide.

### 7.1. Creating a ClusterRole for Reading Only Necessary Resource Types

The following example allows reading a common set of namespaced resources. API groups are listed explicitly instead of using wildcards:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: backstage-kubernetes-reader
rules:
  - apiGroups: [""]
    resources:
      - pods
      - services
    verbs: ["get", "list", "watch"]

  - apiGroups: ["apps"]
    resources:
      - deployments
      - replicasets
      - statefulsets
    verbs: ["get", "list", "watch"]

  - apiGroups: ["networking.k8s.io"]
    resources:
      - ingresses
    verbs: ["get", "list", "watch"]

  - apiGroups: ["autoscaling"]
    resources:
      - horizontalpodautoscalers
    verbs: ["get", "list", "watch"]

  - apiGroups: ["batch"]
    resources:
      - jobs
      - cronjobs
    verbs: ["get", "list", "watch"]

~~~

This template illustrates a constrained resource scope and aligns with the narrowed `objectTypes` list in the next section. Adjust it to match the object types your plugin uses and the API groups of your Kubernetes version. If you keep the default object types list, add read permissions for any remaining types. If metrics lookup is enabled, the metrics API must exist and the credential needs read access to metrics; if `skipMetricsLookup: true` is set, the `metrics.k8s.io` rule is unnecessary.

If Pod logs need to be viewed, grant access specifically to the subresource:

~~~yaml
- apiGroups: [""]
  resources:
    - pods/log
  verbs: ["get"]
~~~

Add read permission for `configmaps` only when genuinely required. ConfigMaps sometimes hold sensitive configuration or misplaced credentials. Do not grant read access to Kubernetes Secrets just to display workload info; if a mandatory use case exists, evaluate the returned data, user permissions, and redaction separately. The Kubernetes plugin only fetches Secrets when they are added to `objectTypes`.

### 7.2. Attaching a RoleBinding to Permitted Namespaces

Suppose Backstage runs in namespace `backstage` with ServiceAccount `backstage-kubernetes-reader`. Create a RoleBinding in the `payments` namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: backstage-kubernetes-reader
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: backstage-kubernetes-reader
    namespace: backstage
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: backstage-kubernetes-reader
~~~

If Backstage also needs to read the `orders` namespace, create an equivalent RoleBinding in that namespace. Do not create RoleBindings in `kube-system`, `default`, or other namespaces without a clear need.

ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: backstage-kubernetes-reader
  namespace: backstage
automountServiceAccountToken: true
~~~

When Backstage runs in-cluster using in-cluster authentication, the backend uses the Pod/ServiceAccount identity. Ensure the deployment specifies the right ServiceAccount:

~~~yaml
spec:
  serviceAccountName: backstage-kubernetes-reader
~~~

### 7.3. Verifying That the RoleBinding Is Properly Scoped

Check that the ServiceAccount can read Pods in the allowed namespace:

~~~bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n payments
~~~

Expected output: `yes`.

Check an unauthorized namespace:

~~~bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n finance
~~~

Expected output: `no`.

Check that there is no cluster-wide access:

~~~bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  --all-namespaces
~~~

Expected output: `no`, provided no ClusterRoleBinding or other binding grants broader scope. `kubectl auth can-i` is an essential verification step before connecting Backstage.

## 8. Restricting Object Types and Custom Resources

RBAC is the mandatory enforcement layer. In addition, you can reduce the data queried by the backend using `objectTypes`:

~~~yaml
kubernetes:
  objectTypes:
    - pods
    - services
    - deployments
    - replicasets
    - statefulsets
    - ingresses
~~~

The list above fetches only the object types needed for the service owner experience. `objectTypes` replaces the default list, so test the UI afterward to confirm required data is still present.

When using custom resources, declare group, API version, and plural:

~~~yaml
kubernetes:
  customResources:
    - group: argoproj.io
      apiVersion: v1alpha1
      plural: rollouts
~~~

You can override `customResources` at the cluster level when clusters support different CRDs. RBAC must also grant read access to the specific custom resource in the needed namespaces; declaring a custom resource does not grant permissions.

### 8.1. `objectTypes` Is Not a Security Boundary

`objectTypes` only controls which resource types the plugin attempts to fetch. Another client or proxy endpoint could still call the Kubernetes API if the credential holds permissions. Therefore:

- Use `objectTypes` to reduce payload size and query load.
- Use Kubernetes RBAC to enforce actual permissions.
- Use the Backstage Permission Framework to control who can call backend endpoints.
- Never add Secrets to the list just to experiment with the UI.

## 9. Choosing Server-side vs. Client-side Authentication

The Kubernetes plugin has its own auth providers; they are not the same as the Auth providers used to sign into Backstage.

| Provider group | Common providers | Behavior |
| --- | --- | --- |
| Server-side | `serviceAccount`, `aws`, `azure`, `googleServiceAccount`, `localKubectlProxy` | Backstage backend authenticates to the cluster; Backstage users share the backend identity's permissions |
| Client-side | `oidc`, `google`, `aks` | Users authenticate to the cluster with their own credentials; Kubernetes RBAC applies per user |

### 9.1. Server-side Authentication

With a server-side provider, the backend calls the Kubernetes API using a service credential. Backstage documentation notes that any user signed into Backstage—including guest users if enabled—may be granted the same Kubernetes access level as that provider.

This model fits when an organization wants to offer a consistent read-only view for service owners. In that case, Backstage's ServiceAccount must have very narrow permissions and the Backstage Permission Framework must restrict who can invoke Kubernetes endpoints.

Example:

~~~yaml
kubernetes:
  clusterLocatorMethods:
    - type: config
      clusters:
        - name: staging-vn
          url: ${K8S_STAGING_API_SERVER}
          authProvider: serviceAccount
          serviceAccountToken: ${K8S_STAGING_TOKEN}
          caData: ${K8S_STAGING_CA_DATA}
          skipTLSVerify: false
~~~

Static tokens must be protected and rotated. For production, prefer workload identity, cloud identity, or short-lived credential issuance supported by your environment. Do not put tokens into Catalog entities or frontend configuration.

### 9.2. Client-side Authentication

With supported OIDC, Google, or AKS providers, each user authenticates to the cluster with their own credentials. The Kubernetes API server enforces that user's RBAC. If Backstage knows about a cluster that the user lacks access to, the cluster may still appear in lists, while resource requests return 401 or 403.

This model fits when Kubernetes access is already managed per individual or group in an IdP or cloud provider. Verify your cluster's OIDC requirements and configure the matching Backstage auth provider. Not every Kubernetes provider supports client-side authentication.

### 9.3. Choosing a Model by Requirement

| Need | Design approach |
| --- | --- |
| All service owners only need read-only access to a set of namespaces | Server-side identity with narrow RoleBindings and Backstage endpoint permissions |
| Each developer has different Kubernetes permissions | Client-side OIDC/Google/AKS and per-user Kubernetes RBAC |
| Staging and production clusters have different sensitivity levels | Separate credentials/ServiceAccounts per cluster |
| Platform team manages many clusters via the Catalog | Catalog cluster locator + `catalogRelation` |

Do not reuse a single privileged service account across multiple clusters if those clusters belong to different trust boundaries. Separating credentials limits the blast radius if a token is compromised.

## 10. Protecting Backstage APIs with the Permission Framework

The Kubernetes plugin integrates with the Backstage Permission Framework. Available permissions:

| Permission | Endpoint | Purpose |
| --- | --- | --- |
| `kubernetes.clusters.read` | `/clusters` | Read cluster information |
| `kubernetes.resources.read` | `/services/:serviceId` and `/resources` | Read Kubernetes resources |
| `kubernetes.proxy` | `/proxy` | Send arbitrary requests to the Kubernetes REST API via proxy |

You must enable the Permission Framework and write a Permission Policy to govern these permissions. `kubernetes.clusters.read` and `kubernetes.resources.read` restrict endpoints at the Backstage tier. Kubernetes RBAC remains the layer deciding which resources the backend credential can read.

### 10.1. Denying the Proxy Without a Clear Use Case

The proxy can forward arbitrary REST requests to the Kubernetes API. It can not only read data but also perform mutating API calls if the credential has the corresponding permissions. For portals that solely display service information, deny `kubernetes.proxy` by default.

Example policy branch:

~~~ts
import {
  AuthorizeResult,
  PolicyDecision,
} from '@backstage/plugin-permission-common';
import {
  PermissionPolicy,
  PolicyQuery,
} from '@backstage/plugin-permission-node';

export class KubernetesPermissionPolicy implements PermissionPolicy {
  async handle(
    request: PolicyQuery,
  ): Promise<PolicyDecision> {
    if (request.permission.name === 'kubernetes.proxy') {
      return { result: AuthorizeResult.DENY };
    }

    // Apply group-based rules for remaining Kubernetes permissions.
    // Do not default to ALLOW for all other permissions in a production policy.
    return { result: AuthorizeResult.DENY };
  }
}
~~~

This example denies the proxy and uses deny as a fallback to demonstrate the deny-by-default principle. A production policy needs allow rules for groups permitted to read `kubernetes.clusters.read` and `kubernetes.resources.read`, while preserving rules for other plugins.

If an internal plugin genuinely requires the proxy, grant it only to a specific user group, constrain the Kubernetes credential to read-only, and monitor audit logs. Do not treat the absence of a proxy button in the frontend as sufficient endpoint protection.

### 10.2. Permissions Do Not Replace Kubernetes RBAC

The Backstage Permission Policy determines which users may call plugin endpoints. Kubernetes RBAC determines which objects the backend identity or user identity may read. Both layers are required:

- If Backstage allows the request but Kubernetes RBAC denies it, the API server returns Forbidden.
- If the Kubernetes ServiceAccount has broad permissions but the Backstage Permission Policy denies the request, it must be blocked before reaching the cluster.
- Only when both layers allow the request does the plugin return data to the frontend.

## 11. Controlling Mutating Operations and Sensitive Data

The Kubernetes plugin defaults to service observation. If Pod deletion is configured in the frontend:

~~~yaml
kubernetes:
  frontend:
    podDelete:
      enabled: false
~~~

Keep `enabled: false` unless there is an explicit requirement to allow restarting Pods from Backstage. If enabled, evaluate user permissions, Kubernetes RBAC `delete` on Pods, and audit workflows. Hiding a button in the frontend cannot replace denying `delete` at the API server.

Data types requiring separate review:

- Pod logs may contain request payloads, emails, tokens, or personal data.
- ConfigMaps may hold sensitive settings even though they should not store secrets.
- Secrets store credentials; never add them to `objectTypes` without clear requirements and controls.
- Metrics can reveal system load and scale; query them only if needed.
- Custom resources may expose deployment config, policies, or operational states.

`skipMetricsLookup: true` prevents the plugin from querying Pod metrics and can reduce required permissions. Select data strictly based on real service owner needs.

## 12. Verifying Configuration Before Production

An access matrix helps validate boundaries across clusters, namespaces, identities, and resources:

| Identity | Cluster | Namespace | Expected result |
| --- | --- | --- | --- |
| Backstage reader service account | `staging-vn` | `payments` | Allowed to read permitted resources |
| Backstage reader service account | `staging-vn` | `finance` | Denied |
| Backstage reader service account | `production-vn` | `payments` | Allowed only if a separate RoleBinding exists |
| Developer using client-side OIDC | `production-vn` | `payments` | Governed by the developer's own Kubernetes RBAC |
| Developer lacking Backstage permission | Any cluster | Any namespace | Backend denies endpoint |
| User unauthorized to call proxy | Any cluster | Any namespace | `kubernetes.proxy` returns DENY |

Verification commands to run with cluster-admin credentials during setup:

~~~bash
kubectl auth can-i get deployments \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n payments

kubectl auth can-i list pods \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n finance

kubectl auth can-i delete pods \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n payments

kubectl auth can-i list pods \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  --all-namespaces
~~~

Expected outputs are `yes`, `no`, `no`, `no` respectively for the example RoleBinding granting read-only access in the `payments` namespace.

Then test through Backstage:

1. Sign in as a user in a group allowed to read Kubernetes data.
2. Open a Component with valid annotations and cluster relation.
3. Verify the Kubernetes tab shows only resources from the expected cluster and namespace.
4. Sign in as a user without permission and verify the API is denied.
5. Attempt to call the proxy endpoint if exposed; verify 403 when policy denies it.
6. Change the namespace annotation to an unauthorized namespace; verify the API server still returns Forbidden.
7. Inspect backend logs and Kubernetes audit logs to confirm denied requests are recorded.

## 13. Common Errors and Fixes

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Kubernetes tab missing | Frontend plugin not installed or entity has no linked data | Check plugin and annotations |
| Tab present but no resources | `kubernetes-id`, namespace, or label selector mismatch | Compare Catalog metadata against Kubernetes object labels |
| Component appears on every cluster | Using `multiTenant` | Switch to `singleTenant` or `catalogRelation` |
| Component cannot find cluster | Missing `backstage.io/kubernetes-cluster` or `dependsOn` | Check service locator and Resource relation |
| Other namespaces still readable | Overly broad RoleBinding/ClusterRoleBinding | Audit bindings; remove unnecessary ClusterRoleBindings |
| API returns 401 | Expired credential or unauthenticated user | Check auth provider and token rotation |
| API returns 403 | Denied by RBAC or Backstage Permission Policy | Check `kubectl auth can-i` and backend permissions |
| Cannot connect to cluster | Wrong API server URL, CA, or TLS | Verify endpoint, `caData`, certificates, and network |
| ConfigMap/Secret resources appear unexpectedly | Overly broad `objectTypes` or RBAC | Remove unwanted object types and tighten RBAC |
| Metrics not shown | Metrics API not installed or missing permission | Check `metrics-server` and `metrics.k8s.io` permissions |
| Proxy permits unwanted operations | `kubernetes.proxy` is ALLOW or credential has mutating rights | Deny proxy or constrain policy and RBAC |
| Works locally but fails in production | Using `localKubectlProxy` or local kubeconfig | Switch to production-ready cluster locator and auth provider |

## 14. Workflow for Implementing Access Restrictions

Follow this sequence:

1. **Classify clusters:** identify staging and production clusters and each cluster's trust boundary.
2. **Select cluster locator:** use `config`, `catalog`, or `gke` locator based on how clusters are managed.
3. **Select service locator:** prefer `singleTenant` or `catalogRelation` when Components do not run on all clusters.
4. **Standardize Catalog metadata:** enforce accurate cluster, namespace, and workload annotations.
5. **Create a dedicated ServiceAccount:** never use cluster-administrator credentials.
6. **Create narrow RBAC:** grant only needed read verbs and bind only to permitted namespaces.
7. **Select auth model:** use a tightly scoped server-side identity or client-side identity when per-user permissions are required.
8. **Configure object types:** fetch only resource types needed for display; exclude Secrets and metrics if unnecessary.
9. **Enable Permission Framework:** allow authorized groups to call `clusters.read` and `resources.read`; deny proxy unless required.
10. **Test the access matrix:** verify both allowed requests and requests that must be denied.
11. **Monitor audits:** inspect Backstage logs and Kubernetes audit logs after deployment.
12. **Review periodically:** audit RoleBindings, service account tokens, Catalog annotations, and cluster lists as the organization evolves.

## 15. Hands-On Exercises

### Exercise A — Restricting a Component to One Cluster

An organization has two clusters: `staging-vn` and `production-vn`. Component `orders-api` runs only on production.

Requirements:

1. Configure both clusters via `clusterLocatorMethods`.
2. Select `singleTenant` and declare `backstage.io/kubernetes-cluster`.
3. Explain what happens if the cluster annotation is omitted.
4. Propose how to verify that the Component is not queried on staging.

### Exercise B — Restricting Namespaces with RBAC

Backstage runs in namespace `backstage`; the service may only view resources in namespace `payments`.

Requirements:

1. Create ServiceAccount `backstage-kubernetes-reader`.
2. Create a ClusterRole granting read-only access to Pods, Services, and Deployments.
3. Create a RoleBinding in `payments`.
4. Prove that the ServiceAccount cannot list Pods in `finance` or across all namespaces.

### Exercise C — Distinguishing Annotations from Actual Permissions

A Component declares `backstage.io/kubernetes-namespace: finance`, but the service account only has a RoleBinding in `payments`.

Requirements:

1. Predict the Kubernetes API result.
2. Explain why annotations do not grant permissions.
3. State how to verify this with `kubectl auth can-i`.
4. Propose how to handle Catalog metadata with an incorrect namespace.

### Exercise D — Choosing Server-side vs. Client-side Authentication

A Platform team wants all service owners to have read-only access to staging data, while production may only be viewed by individuals holding dedicated Kubernetes permissions.

Requirements:

1. Select auth providers for staging and production.
2. Contrast server-side provider permissions with client-side OIDC.
3. Propose how to restrict Backstage endpoints with the Permission Framework.
4. Explain why Kubernetes RBAC must still be enforced at the API server.

### Exercise E — Assessing Kubernetes Proxy Risks

An internal plugin wants to use `/api/kubernetes/proxy` to read a custom resource.

Requirements:

1. Explain why the proxy can issue arbitrary REST requests.
2. Write a policy denying `kubernetes.proxy` for regular users.
3. Propose how to restrict the group allowed to use the proxy.
4. Define the minimum verbs and resource scope for the Kubernetes credential.

## 16. Key Takeaways

The cluster locator determines which clusters Backstage can connect to; the service locator determines which clusters to search for a Component. Annotations like `backstage.io/kubernetes-namespace`, `backstage.io/kubernetes-id`, and label selectors help find the right workloads, but Kubernetes RBAC decides which namespaces and objects a credential may read.

With server-side authentication, every user shares the backend identity's scope, making narrow RoleBindings and the Backstage Permission Framework essential. With client-side OIDC/Google/AKS, Kubernetes RBAC can apply per user. Restrict object types, avoid exposing Secrets, lock down the proxy, and test both allowed and denied requests before promoting the integration to production.

## Official References

- [Kubernetes Overview](https://backstage.io/docs/features/kubernetes/)
- [Kubernetes Installation](https://backstage.io/docs/features/kubernetes/installation/)
- [Configuring Kubernetes Integration](https://backstage.io/docs/features/kubernetes/configuration/)
- [Kubernetes Authentication](https://backstage.io/docs/features/kubernetes/authentication/)
- [Kubernetes Permissions](https://backstage.io/docs/features/kubernetes/permissions/)
- [Kubernetes Backend Proxy Endpoint](https://backstage.io/docs/features/kubernetes/proxy/)
- [Kubernetes Troubleshooting](https://backstage.io/docs/features/kubernetes/troubleshooting/)
- [Backstage Permission Framework Overview](https://backstage.io/docs/permissions/overview/)
