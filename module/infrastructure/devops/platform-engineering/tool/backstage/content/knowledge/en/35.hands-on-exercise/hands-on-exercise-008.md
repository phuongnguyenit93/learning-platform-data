# Integrating Pipeline or Kubernetes Status into the Entity Page

In the `DEVOPS_BACKSTAGE` module, Backstage connects the Software Catalog with DevOps tools so developers can view service information in one place. An entity can describe its owner, repository, TechDocs documentation, and runtime resources. By integrating pipeline or Kubernetes status into the entity page, users can quickly answer operational questions: did the latest build succeed or fail, which version is the workload running, which Pods are NotReady, and which team owns the service.

This hands-on exercise uses the `payments-api` entity. You will declare metadata in the Software Catalog, label Kubernetes workloads to match the entity, configure the Kubernetes plugin with read-only permissions, and add a status tab to the entity page. The exercise also presents the CI/CD integration path using the GitHub Actions plugin so you can choose the appropriate status source. Finally, you test access permissions, displayed data, integration error handling, and secure portal deployment.

## 1. Expected Outcomes

After this hands-on exercise, you will be able to:

- Identify the entity to link with pipelines or Kubernetes workloads.
- Declare owner, system, repository, and correct annotations in `catalog-info.yaml`.
- Connect the Kubernetes plugin to a cluster using a read-only identity.
- Label Deployments/Pods so Backstage locates the entity's exact resources.
- Add a Kubernetes tab to the entity page via the frontend plugin.
- Integrate pipeline status from an appropriate provider and display it on the same entity page.
- Distinguish Catalog ownership metadata from actual access permissions in Kubernetes, GitHub, or CI/CD systems.
- Test data paths, diagnose errors, and deploy portal changes safely.

## 2. Integration Architecture

Backstage does not automatically infer all operational states solely from a component name. Systems must share stable linking keys so plugins know which data belongs to which entity.

```mermaid
flowchart LR
    A[Software Catalog Entity<br/>payments-api] --> B[Entity Page]
    A --> C[Annotations / Owner / System]
    C --> D[Kubernetes Plugin]
    C --> E[CI/CD Plugin]
    D --> F[Kubernetes Backend]
    F --> G[Kubernetes API<br/>Deployments / Pods / Services]
    E --> H[CI Provider API<br/>Workflow Runs]
    B --> I[Kubernetes Tab]
    B --> J[CI/CD Tab]
    G --> I
    H --> J
```

The data flow can be summarized as follows:

1. Software Catalog stores the entity and linking annotations.
2. Frontend reads the current entity and renders appropriate plugins.
3. Backend plugins use server-configured credentials to query Kubernetes or the CI provider.
4. Plugins map results back to the entity and render status on the entity page.

Entity annotations are linking keys, not credentials. `spec.owner` describes the responsible team; it does not automatically grant permission to view Pods, read logs, or run pipelines.

## 3. Preparing the Entity and Ownership Metadata

Create or update `catalog-info.yaml` in the `payments-api` repository:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  title: Payments API
  description: API handling payments and transaction status
  annotations:
    backstage.io/kubernetes-id: payments-api
    backstage.io/kubernetes-namespace: payments
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir: .
  tags:
    - java
    - payments
    - kubernetes
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/payment-platform
  dependsOn:
    - resource:default/payments-database
```

Values such as `acme`, namespaces, owner, system, and resources are examples; substitute the actual names in your Catalog. `backstage.io/kubernetes-id` is the key used to locate workloads bearing the matching label. `backstage.io/kubernetes-namespace` narrows the namespace to search. `github.com/project-slug` tells the GitHub Actions plugin which repository contains workflows.

### 3.1. Declaring the Owner in the Software Catalog

The entity `group:default/payments` must exist in the Catalog, for example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Team owning payment services
spec:
  type: team
  profile:
    displayName: Payments Team
  children: []
```

In real organizations, Groups are typically synchronized from an identity source or directory provider. Do not create fake Groups just to make an entity valid; use the exact namespace and owner name managed by your organization.

### 3.2. Verifying the Entity After Registration

Register `catalog-info.yaml` via the Catalog Import flow or the discovery mechanism used by your organization. Open the Catalog and verify:

- The entity has kind `Component`, name `payments-api`, and the desired namespace.
- Owner points to a valid Group.
- System and dependencies resolve properly.
- Kubernetes and GitHub repository annotations appear in metadata.
- TechDocs reference points to a valid documentation location if the repository has TechDocs enabled.

If the entity has not appeared yet, inspect catalog locations, repository read permissions, and ingestion errors before proceeding to plugin configuration.

## 4. Labeling Kubernetes Resources for the Entity

The Kubernetes plugin needs to find the exact resources belonging to `payments-api`. Attach the same `backstage.io/kubernetes-id` key to the metadata of both the workload and the Pod template.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments
  labels:
    app.kubernetes.io/name: payments-api
    backstage.io/kubernetes-id: payments-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: payments-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: payments-api
        backstage.io/kubernetes-id: payments-api
    spec:
      containers:
        - name: api
          image: registry.example.com/payments-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
```

Replace the image digest with a real value from the registry. Keep the Deployment selector using its own application label; do not alter existing selectors just to add Backstage labels. Linking labels should be added to both the resource and Pod template so the plugin can correlate workloads and Pods.

If one entity has multiple workloads, adopt a consistent labeling convention. A selector annotation can be used to match different labels when needed, but avoid overly broad selectors that cause an entity to display another service's resources. Never assign the same ID to two unrelated components.

Apply the manifest and inspect labels:

```bash
kubectl apply -f k8s/payments-api-deployment.yaml

kubectl get deployment payments-api -n payments \
  -o jsonpath='{.metadata.labels.backstage\.io/kubernetes-id}{"\n"}'

kubectl get pods -n payments \
  -l backstage.io/kubernetes-id=payments-api --show-labels
```

The expected result is that the Deployment and Pods of `payments-api` share the same ID. If workloads are generated by Helm, Kustomize, or a Software Template, update the source manifests/templates so labels are not lost on the next render or deploy.

## 5. Configuring the Kubernetes Plugin Backend

The Kubernetes plugin consists of a backend querying the Kubernetes API and a frontend displaying resources on the entity page. Install packages compatible with your Backstage version; check release notes and the repository lockfile rather than upgrading a single package to an incompatible version.

In a Backstage monorepo using Yarn, example package installation:

```bash
yarn --cwd packages/backend add @backstage/plugin-kubernetes-backend
yarn --cwd packages/app add @backstage/plugin-kubernetes
```

### 5.1. Registering the Backend Plugin

With the new backend system, add the plugin to `packages/backend/src/index.ts`:

```typescript
backend.add(import('@backstage/plugin-kubernetes-backend'));
```

Place this line alongside other backend plugins before `backend.start()`. If the app uses the legacy backend system, follow the migration guide for your exact Backstage version; do not mix legacy router configuration and new backend modules in the same change without a migration plan.

### 5.2. Declaring the Cluster Locator

In `app-config.yaml`, configure the cluster the backend is permitted to read:

```yaml
kubernetes:
  serviceLocatorMethod:
    type: multiTenant
  clusterLocatorMethods:
    - type: config
      clusters:
        - name: payments-prod
          url: https://kubernetes-api.example.internal
          authProvider: serviceAccount
          serviceAccountToken: ${K8S_BACKSTAGE_TOKEN}
          caData: ${K8S_BACKSTAGE_CA_DATA}
          skipTLSVerify: false
          skipMetricsLookup: true
          namespaces:
            - payments
```

This is an illustrative configuration for a cluster locator using a service account. Credential formats and configuration fields may change across plugin versions; check the schema of the installed package before applying. Token and CA data must be supplied via a secret manager or backend runtime environment injection, never committed as literal values into Git.

`multiTenant` enables the plugin to locate resources by entity and cluster/namespace mapping. If your organization uses a custom Kubernetes service locator or cluster discovery, choose the corresponding locator and explicitly declare which clusters fall within the portal's scope.

### 5.3. Read-Only RBAC for Backstage

The backend only needs to read workload status. Create a ServiceAccount for the backend in the `backstage` namespace:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: backstage-kubernetes-reader
  namespace: backstage
```

Grant a read-only Role for resources in the `payments` namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: backstage-kubernetes-reader
  namespace: payments
rules:
  - apiGroups: [""]
    resources:
      - pods
      - services
      - endpoints
      - events
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources:
      - deployments
      - replicasets
      - statefulsets
      - daemonsets
    verbs: ["get", "list", "watch"]
  - apiGroups: ["batch"]
    resources:
      - jobs
      - cronjobs
    verbs: ["get", "list", "watch"]
  - apiGroups: ["networking.k8s.io"]
    resources:
      - ingresses
    verbs: ["get", "list", "watch"]
---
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
  kind: Role
  name: backstage-kubernetes-reader
```

This Role is only a minimal example; required resources depend on workload types and plugin/version capabilities. If metrics are needed, grant read access to metrics resources separately and configure an appropriate metrics provider. Never grant `secrets`, `pods/exec`, `pods/portforward`, create/update/delete permissions, or `cluster-admin` solely to display status.

If the portal needs visibility across multiple namespaces, create Roles/RoleBindings per approved namespace or use a carefully scoped ClusterRole/ClusterRoleBinding. Do not open cluster-wide permissions merely for configuration convenience.

### 5.4. Verifying Permissions Before Enabling the UI

Check that the RoleBinding grants permissions to the right identity:

```bash
kubectl auth can-i get pods \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n payments

kubectl auth can-i list deployments \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n payments

kubectl auth can-i get secrets \
  --as=system:serviceaccount:backstage:backstage-kubernetes-reader \
  -n payments
```

The first two commands must return `yes`; the command to read Secrets must return `no`. If impersonation commands require cluster-admin privileges, the operator running the check must use an appropriately authorized identity; do not grant that privilege to the Backstage runtime.

## 6. Adding the Kubernetes Tab to the Entity Page

In `packages/app/src/components/catalog/EntityPage.tsx`, import the plugin component and predicate:

```typescript
import {
  EntityKubernetesContent,
  isKubernetesAvailable,
} from '@backstage/plugin-kubernetes';
import {
  EntityLayout,
  EntitySwitch,
} from '@backstage/plugin-catalog';
```

Add the route to the entity layout:

```tsx
const serviceEntityPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      {/* Keep existing overview cards of the application */}
      <Grid container spacing={3}>
        <Grid item xs={12}>
          <EntityAboutCard variant="gridItem" />
        </Grid>
      </Grid>
    </EntityLayout.Route>

    <EntitySwitch>
      <EntitySwitch.Case if={isKubernetesAvailable}>
        <EntityLayout.Route path="/kubernetes" title="Kubernetes">
          <EntityKubernetesContent />
        </EntityLayout.Route>
      </EntitySwitch.Case>
    </EntitySwitch>
  </EntityLayout>
);
```

The snippet above illustrates route placement; preserve existing imports, cards, and layout in your app. If `EntityPage.tsx` already has an `EntitySwitch`, add the Kubernetes `Case` inside the existing switch rather than creating nested layouts. `EntityKubernetesContent` displays when the entity carries annotations/metadata recognized by the plugin.

Start the app, open the `payments-api` entity, and select the Kubernetes tab. Verify that the plugin displays the right cluster, namespace, Deployment, and Pods. Never use Pod status from a different namespace to conclude an entity is healthy.

## 7. Alternative Path: Integrating CI/CD Pipeline Status

If the entity page needs to show developers the latest build/deploy status, integrate the plugin for your CI provider. Backstage does not enforce a single pipeline API across all systems; the plugin must match the provider in use and how workflows are structured.

Example with GitHub Actions:

1. Install `@backstage/plugin-github-actions` into the app matching your current Backstage version.
2. Declare the `github.com/project-slug: acme/payments-api` annotation in the Component entity.
3. Configure proxy/backend credentials to call the GitHub API from the server.
4. Add `EntityGithubActionsContent` to the CI/CD route on the entity page.

Frontend route example:

```tsx
import {
  EntityGithubActionsContent,
  isGithubActionsAvailable,
} from '@backstage/plugin-github-actions';

// Add to existing EntityLayout:
<EntitySwitch>
  <EntitySwitch.Case if={isGithubActionsAvailable}>
    <EntityLayout.Route path="/ci-cd" title="CI/CD">
      <EntityGithubActionsContent />
    </EntityLayout.Route>
  </EntitySwitch.Case>
</EntitySwitch>
```

Proxy endpoint example:

```yaml
proxy:
  endpoints:
    '/github-actions/api':
      target: https://api.github.com
      changeOrigin: true
      headers:
        Authorization: Bearer ${GITHUB_ACTIONS_READ_TOKEN}
        Accept: application/vnd.github+json
        X-GitHub-Api-Version: '2022-11-28'
```

Proxy paths and provider settings must match the documentation of the installed GitHub Actions plugin version. Use a fine-grained token with read-only permissions to required repository metadata and Actions/workflow runs. Inject the token into the backend proxy; never place it in public `app-config`, frontend bundles, catalog annotations, or browser storage.

If your organization uses Jenkins, GitLab CI, Azure DevOps, or an internal system, pick the corresponding plugin or write a small integration plugin against supported APIs. Do not attach GitHub annotations to a repository that does not use GitHub Actions just to make the example work.

### 7.1. Placing Pipeline and Kubernetes Status Side by Side

An entity page can have both tabs:

- **CI/CD:** workflow runs, branch/commit, build/test/deploy status, and last run timestamp.
- **Kubernetes:** cluster, namespace, Deployment rollout, Pod readiness, and runtime status.

The two data sources complement each other. A green pipeline does not prove the workload rolled out successfully; Ready Pods do not prove the pipeline, tests, or business checks passed. Operators should inspect the commit/image digest in the pipeline and cross-check it against the image running in Kubernetes.

## 8. Connecting Software Templates and TechDocs to the Entity Experience

When developers create a new service via a Software Template, the template should pre-generate metadata and labels so the entity page works right away:

- `catalog-info.yaml` includes `spec.owner`, `spec.system`, repository annotation, and Kubernetes ID.
- Deployment manifests include the same `backstage.io/kubernetes-id` on resource/Pod labels.
- Pipeline workflows reside in the repository and can be detected by the CI provider plugin.
- TechDocs configures `mkdocs.yml` and `backstage.io/techdocs-ref` if the template generates documentation.
- README/runbook explains how to debug health checks, rollouts, and pipelines.

This eliminates the need for creators to manually remember each annotation. However, templates must use valid owners/systems from form inputs or policy; never hardcode the same team for every component.

TechDocs can be opened from the same entity page, allowing developers to jump from runtime status to runbooks and architecture without leaving the portal. TechDocs content should explain ownership, dependencies, dashboards, alerts, and incident response; never include credentials or sensitive internal endpoints in widely visible docs.

## 9. Identity, Ownership, and Data Access Control

Distinguish three layers:

| Layer | Question Answered | Mechanism |
|---|---|---|
| Catalog ownership | Who is responsible for the component? | `spec.owner`, Group/User entities, and catalog relations |
| Backstage identity | Who is logged into the portal? | Authentication provider, sign-in resolver, and user/group identity |
| Runtime authorization | Which resources can the backend read or act on? | Kubernetes RBAC, GitHub token scope, CI provider permissions, and Backstage permission policy |

A user belonging to Group `payments` is not automatically granted Kubernetes permissions. Similarly, a Backstage backend using a service account to read Pods can see data across multiple entities; if every portal user can view that page, evaluate whether that aligns with data classification policies.

For sensitive runtime data or multi-tenant environments:

- Restrict which clusters/namespaces the backend plugin can access.
- Do not grant permissions to read Secrets, exec, or modify workloads when only status is needed.
- Apply the Backstage permission framework or backend/proxy authorization if certain entities should only be viewed by specific groups.
- Do not treat hiding tabs on the frontend as the sole security control; the backend must still authenticate/authorize requests.
- Separate credentials by environment or trust boundary when the portal manages multiple clusters.
- Audit access and permission changes; never log tokens or secret data.

## 10. End-to-End Integration Testing

Follow this sequence to isolate errors:

### Step 1 — Check Catalog

- Open the `payments-api` entity.
- Confirm owner, system, repository annotation, and Kubernetes annotation.
- Confirm there are no duplicate entities or catalog processing errors.

### Step 2 — Check Kubernetes Discovery

- Confirm the backend can connect to the cluster over TLS.
- Confirm the service account can read Pods/Deployments in the `payments` namespace.
- Confirm the service account cannot read Secrets.
- Cross-check `backstage.io/kubernetes-id` between the entity and resources/Pods.
- Open the Kubernetes tab and verify workloads display properly.

### Step 3 — Check Live Status

In a test cluster, perform a controlled update to the image or readiness probe to trigger an active rollout. Observe:

- Desired replicas and available replicas.
- Pod Pending/Ready/NotReady states and restart counts.
- Deployment rollout status and events.
- When status changes appear on the entity page.

Never intentionally break production to test the UI. Use a lab namespace or staging environment.

### Step 4 — Check CI/CD (if implementing this path)

- Confirm the repository slug matches the entity.
- Run one successful test workflow and one intentional failure in a lab repository.
- Verify the entity page shows the right runs, branch/commit, and status.
- Confirm tokens are used backend-only and do not appear in DevTools/network responses.

### Step 5 — Reconcile Pipeline with Runtime

Compare the commit/digest in the workflow run with the image reference of the Deployment and Pods. If the pipeline just deployed commit `abc123` while Pods still run an old digest, a green CI status does not mean the release reached the cluster. Note synchronization latency and investigate the rollout/GitOps controller.

## 11. Troubleshooting

| Symptom | Common Cause | What to Check |
|---|---|---|
| Entity has no Kubernetes tab | Missing annotation or predicate mismatch | Check entity metadata and `isKubernetesAvailable` |
| Tab opens but shows no resources | Wrong label ID, wrong namespace, or overly narrow selector | Compare annotation with Pod/Deployment labels and namespace |
| Backend returns 401/403 | Expired token or RBAC lacks read permissions | Check backend logs, token injection, and `kubectl auth can-i` |
| Backend cannot connect to cluster | Wrong URL, CA, DNS, network policy, or TLS | Check connectivity from backend runtime and CA certificate |
| Deployment shows but Pods do not | Pod template missing label or plugin queries different resource | Check labels on Pods, selectors, and plugin version |
| Metrics missing | Metrics API not enabled or missing permissions | Check metrics-server/provider and plugin config; workload status may still display |
| GitHub Actions tab empty | Wrong repository annotation, wrong proxy route/token, or no runs | Check project slug, proxy logs, and Actions read permissions |
| Pipeline green but runtime stale | Pipeline only builds/tests or deploy not complete | Compare digest/commit against running image and rollout status |
| Users outside team see sensitive data | Backend uses shared identity without entity-level authorization | Review permission policy and allowed data visibility scope |

Never fix a 403 error by granting `cluster-admin` or full owner tokens. Identify the exact API/resource needed for reading and grant minimal permissions.

## 12. Deploying the Portal Safely

Before promoting the integration to a production portal:

1. Pin plugin versions to the Backstage release and verify dependency compatibility.
2. Store credentials in a secret manager or runtime secret injection.
3. Enable TLS verification; never set `skipTLSVerify: true` to bypass CA errors.
4. Grant read-only Kubernetes RBAC scoped by namespace/cluster.
5. Scope CI tokens by repository with minimal permissions.
6. Verify access permissions for entity/runtime data across user groups.
7. Restrict backend egress to only required Kubernetes APIs and CI providers.
8. Enable health checks, structured logs, metrics, and alerts for backend plugins.
9. Never put secrets, tokens, or sensitive payloads in Catalog metadata/TechDocs.
10. Maintain a rollback plan for config/plugins in case backend startup or entity pages fail.

When deploying via Kubernetes, Rolling Updates can be used for Backstage backend/frontend if both versions are compatible with the database, plugin APIs, and config. Monitor readiness, error rates, and backend dependencies before scaling replicas. If a plugin requires migrations or incompatible config changes, follow Backstage's migration process instead of assuming swapping the image is sufficient.

## 13. Extended Exercises

### Exercise A — Displaying Kubernetes Status

1. Create the `payments-api` entity with owner and Kubernetes annotations.
2. Add `backstage.io/kubernetes-id` to Deployment and Pod labels.
3. Configure the Kubernetes backend with a read-only service account.
4. Add the Kubernetes tab to `EntityPage`.
5. Capture Deployment/Pod status and document a Pod NotReady scenario.

### Exercise B — Displaying Pipeline Status

1. Attach the repository slug to the entity.
2. Install the matching CI provider plugin (GitHub Actions if using GitHub).
3. Configure the backend proxy/token with minimal read permissions.
4. Add the CI/CD tab to the entity page.
5. Run successful and failed workflows in the lab repository; verify status in the portal.

### Exercise C — Linking Pipeline to Runtime

1. Extract the commit and image digest from a pipeline run.
2. Compare with the Deployment Pod template and runtime image ID.
3. Trigger a staging rollout with a readiness delay.
4. Observe pipeline status and Kubernetes status changing at different times.
5. Write a runbook clarifying who responds when the pipeline is green but the workload has not reached Available.

### Completion Criteria

| Item | Passing Evidence |
|---|---|
| Catalog metadata | Entity has accurate owner, system, repository, and annotations |
| Kubernetes mapping | Workloads and Pods are linked to the right entity by label |
| Backend access | Plugin queries required resources; cannot read Secrets |
| Entity page | Kubernetes or CI/CD tab displays live status of the right entity |
| Version traceability | Pipeline commit/digest can be reconciled with running image |
| Security | Credentials stay backend-only, TLS enabled, least privilege, and access boundaries verified |
| Operations | Troubleshooting instructions and plugin config rollback plan exist |

## 14. Handover Checklist

- [ ] `catalog-info.yaml` has `spec.owner` and required annotations.
- [ ] Owner/Group exists and is synced properly in the Catalog.
- [ ] Kubernetes ID on the entity matches labels on Deployments and Pods.
- [ ] Backend plugins are registered matching the backend system of the version in use.
- [ ] Cluster locator points to the right API endpoint and verifies TLS.
- [ ] Service account has required get/list/watch permissions within approved scope.
- [ ] Service account cannot read Secrets or mutate workloads.
- [ ] Entity page displays tabs only when the entity has matching annotations.
- [ ] Pipeline plugin points to the right repository and credentials are read-only.
- [ ] Pipeline commits/image digests can be reconciled with runtime.
- [ ] Permission policies and data visibility have been reviewed.
- [ ] Backend logs/metrics do not leak tokens or sensitive data.
- [ ] Disconnected plugin, insufficient RBAC, and NotReady workload scenarios have been tested.
- [ ] Integration owner, runbook, and rollback plan are in place.

Upon completion, the `payments-api` entity page becomes an operational lookup hub: developers know who owns the service, where the repository and docs live, what state the pipeline is in, and how Kubernetes workloads are running. Integration quality depends on accurate linking metadata, least-privilege backend credentials, and the ability to reconcile pipeline state with runtime; displaying a green badge alone is not enough to prove a release is healthy.
