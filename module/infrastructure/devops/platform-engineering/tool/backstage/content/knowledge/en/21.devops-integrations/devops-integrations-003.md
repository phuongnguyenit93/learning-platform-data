# Connecting Deployment Information from Argo CD or Equivalent Tools

## 1. Goal of Deployment Information Integration

Developers often have to open multiple systems to answer basic questions: which environment is the service running in, which version is deployed, did the last sync succeed or fail, are the Kubernetes resources healthy, and which team is responsible when a deployment runs into trouble. A developer portal can bring this information onto the same page as the source repository, APIs, ownership, and operational documentation.

Argo CD is a natural data source when an organization practices GitOps. Argo CD tracks the desired state in Git, compares it against live state on the cluster, and reconciles according to policy. Backstage can connect to Argo CD to display Applications, sync status, health status, revisions, and deployment history on a Catalog entity page.

In the **DEVOPS_BACKSTAGE** module, this integration turns the Software Catalog into an observation hub for the service lifecycle. Developers open a Component to view metadata, owner, TechDocs, and deployment details. The Platform Team standardizes how Catalog entities map to Argo CD Applications, manages multiple Argo CD instances, and grants project-scoped read permissions.

## 2. Distinguishing CI, GitOps, and Runtime States

Do not collapse all deployment statuses into a single label. Different systems track different stages:

| Source | Question answered | Example statuses |
| --- | --- | --- |
| CI pipeline | Did building, testing, and packaging the artifact succeed? | success, failed, cancelled |
| Git repository | Which commit holds the desired configuration? | branch, tag, commit SHA |
| Argo CD | Has the cluster synced with the desired state in Git? | Synced, OutOfSync, Unknown |
| Argo CD health | How healthy are the workloads evaluated to be? | Healthy, Progressing, Degraded, Missing |
| Kubernetes | What is the current state of resources in the cluster? | Available replicas, Pod phase, conditions |
| Runtime observability | Is the service serving requests within SLA? | latency, error rate, availability |

A passing CI pipeline does not mean deployment is complete. Nor does Argo CD reporting `Synced` mean the service is operating properly: sync describes the diff between desired and live state, while health describes resource evaluation. To know whether a service is truly serving users, combine health checks, metrics, logs, and traces.

## 3. Architecture of the Argo CD Integration with Backstage

The Community Argo CD plugin consists of two separate packages: frontend and backend. The backend connects to the Argo CD API using server-managed credentials; the frontend displays deployment information on the entity page.

~~~mermaid
flowchart LR
    CAT[Software Catalog Component] --> ANN[Argo CD annotations]
    ANN --> FE[Backstage Argo CD frontend]
    FE --> BE[Argo CD backend plugin]
    BE --> AUTH[Instance config and token]
    AUTH --> API[Argo CD API]
    API --> BE
    BE --> FE
    FE --> UI[Deployment Summary and Lifecycle]
    GIT[Git desired state] --> APP[Argo CD Application]
    APP --> K8S[Kubernetes cluster]
~~~

| Component | Responsibility |
| --- | --- |
| Catalog entity | Declares service, owner, System, and Application mapping metadata |
| Frontend plugin | Displays Deployment Summary and Deployment Lifecycle |
| Backend plugin | Calls the Argo CD API, selects the instance, and returns data to the frontend |
| `argocd.appLocatorMethods` | Declares the Argo CD instances the backend is allowed to connect to |
| Argo CD token | Authenticates the backend to Argo CD according to granted permissions |
| Argo CD Application | Describes source, destination, project, sync policy, and deployment status |
| Kubernetes | Where workloads are actually created and run |

Backstage does not replace the Argo CD controller. Argo CD continues reconciling desired state; Backstage reads and presents data from Argo CD.

## 4. Choosing the Right Plugin

There are multiple Argo CD plugin implementations for Backstage. Select one plugin family based on required capabilities and operational practices.

| Option | Packages | Characteristics |
| --- | --- | --- |
| Backstage Community Argo CD | `@backstage-community/plugin-argocd` and `@backstage-community/plugin-argocd-backend` | Separate frontend/backend, supports multi-instance, annotations, deployment lifecycle/summary, and Actions API |
| Roadie Argo CD | `@roadiehq/backstage-plugin-argo-cd` and `@roadiehq/backstage-plugin-argo-cd-backend` | Alternative implementation with its own proxy/backend configuration and version-specific annotations |
| Custom integration | Organization-built backend module/API client | Suitable when custom data or workflows are needed that existing plugins do not support |

These packages are mutually exclusive alternatives. Do not mix the frontend of one family with the backend or annotation contract of another without verifying compatibility. The examples in this lesson use the **Backstage Community Argo CD plugin** as the primary flow because its package docs explicitly cover multi-instance config, annotations, and the Actions API. If your system standardizes on the Roadie plugin, follow the README for your exact version.

## 5. Installing the Argo CD Backend Plugin

From the root of your Backstage app, install the backend package:

~~~bash
yarn --cwd packages/backend add @backstage-community/plugin-argocd-backend
~~~

Register the plugin in `packages/backend/src/index.ts`:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage-community/plugin-argocd-backend'));

backend.start();
~~~

The backend plugin provides an intermediary API for the frontend to query Argo CD. Keeping credentials on the backend prevents tokens from ending up in the JavaScript bundle or direct browser-to-Argo-CD requests.

After adding the package, verify version compatibility with your Backstage release, run backend typecheck/build, and check startup logs to confirm the plugin mounted cleanly.

## 6. Configuring a Single Argo CD Instance

The backend plugin uses `argocd.appLocatorMethods` to declare instances. Simple configuration:

~~~yaml
argocd:
  appLocatorMethods:
    - type: 'config'
      instances:
        - name: primary
          url: https://argocd.example.com
          token: ${ARGOCD_AUTH_TOKEN}
~~~

| Field | Meaning |
| --- | --- |
| `type: config` | Selects the locator that reads instances from config |
| `name` | Logical name used to reference the instance from Catalog annotations |
| `url` | Base URL of the Argo CD server |
| `token` | Access token used by the backend when calling the Argo CD API |

The instance name `primary` is an organization-chosen logical name and does not have to match the hostname. Keep names stable because Catalog entities can reference them via `argocd/instance-name`.

Tokens should be injected from a secret manager or backend runtime environment variables. Never commit real tokens into `app-config.yaml`, write tokens in `catalog-info.yaml`, or expose tokens in frontend configuration.

## 7. Configuring Multiple Argo CD Instances

Organizations may run separate Argo CD instances for development, staging, production, or by region/business unit. Declare each instance with its own credentials:

~~~yaml
argocd:
  appLocatorMethods:
    - type: 'config'
      instances:
        - name: production
          url: https://argocd-prod.example.com
          token: ${ARGOCD_PROD_TOKEN}
        - name: staging
          url: https://argocd-staging.example.com
          token: ${ARGOCD_STAGING_TOKEN}
        - name: development
          url: https://argocd-dev.example.com
          token: ${ARGOCD_DEV_TOKEN}
~~~

The backend plugin currently supports authentication methods in priority order: instance-specific token, instance-specific username/password, then default username/password at the `argocd` level. Per-instance access tokens are usually easier to manage and revoke independently.

If no instance is specified on a Catalog entity, the plugin may search across all configured instances. In multi-instance environments, specify `argocd/instance-name` explicitly to avoid unnecessary queries and reduce Application lookup latency.

## 8. Mapping Catalog Entities to Argo CD Applications

Backstage needs to know which Application corresponds to the Component being viewed. The Community plugin supports two main approaches:

- **`argocd/app-selector`**: selects Applications matching a label selector; suited when one Component maps to multiple Argo CD Applications.
- **`argocd/app-name`**: specifies a single Application name; suited for one-to-one mappings.

Do not declare both annotations on the same entity because the plugin treats that as a conflicting configuration.

Example of a Component mapped to Applications labeled `app.kubernetes.io/instance=payments-api`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing API
  annotations:
    argocd/app-selector: 'app.kubernetes.io/instance=payments-api'
    argocd/project-name: payments
    argocd/instance-name: production
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: system:default/commerce-platform
~~~

Example mapping a single specific Application:

~~~yaml
metadata:
  name: payments-worker
  annotations:
    argocd/app-name: payments-worker
    argocd/project-name: payments
    argocd/instance-name: production
~~~

`argocd/app-selector` can return multiple matching Applications. `argocd/app-name` is retained for single-application configuration compatibility and has a limitation: it returns the first Application from each instance. If an entity needs to show multiple Applications, use the selector.

## 9. Additional Annotations and Application Namespace

The Community plugin supports additional annotations:

| Annotation | Meaning |
| --- | --- |
| `argocd/project-name` | Filters/identifies the Argo CD Project containing the Application |
| `argocd/app-namespace` | Namespace where the Argo CD Application resource is stored when `applications-in-any-namespace` is enabled |
| `argocd/instance-name` | Specifies one or more instance names from the backend config |

Example:

~~~yaml
metadata:
  annotations:
    argocd/app-selector: 'app.kubernetes.io/part-of=commerce'
    argocd/project-name: commerce
    argocd/app-namespace: argocd-apps
    argocd/instance-name: 'production,staging'
~~~

`argocd/app-namespace` is the namespace of the Application custom resource itself in Kubernetes, not the target namespace where the workload is deployed. The destination namespace is defined in the Argo CD Application's `spec.destination.namespace`. These two concepts are easily confused when Argo CD manages Applications in arbitrary namespaces.

The `argocd/app-namespace` annotation accepts only a single namespace. If you need to query Applications across multiple namespaces, use `argocd/app-selector` to filter by labels instead of trying to pass a list of namespaces into this annotation.

If `argocd/instance-name` is omitted, the plugin searches all configured instances. When the annotation lists multiple names, separate them with commas; display order follows the order declared.

## 10. Installing the Argo CD Frontend Plugin with the New Frontend System

Install the frontend package:

~~~bash
yarn workspace app add @backstage-community/plugin-argocd
~~~

With the New Frontend System, add the plugin and translations module to `features`:

~~~tsx
import argocdPlugin, {
  argocdTranslationsModule,
} from '@backstage-community/plugin-argocd';

export const app = createApp({
  features: [
    // Other features
    argocdPlugin,
    argocdTranslationsModule,
  ],
});
~~~

The Deployment Summary and Deployment Lifecycle tabs are automatically registered for entities with Argo CD annotations. The tabs are only shown to users granted `argocd.view.read`; this permission also requires `catalog.entity.read` per the plugin's permission topology.

## 11. Integrating with the Classic/Legacy Frontend

If your app does not yet use the New Frontend System, import from the `/legacy` subpath:

~~~tsx
import {
  ArgocdDeploymentSummary,
  ArgocdDeploymentLifecycle,
  isArgocdConfigured,
} from '@backstage-community/plugin-argocd/legacy';
~~~

Add the summary card to the Component overview:

~~~tsx
const overviewContent = (
  <Grid container spacing={3} alignItems="stretch">
    <EntitySwitch>
      <EntitySwitch.Case if={entity => Boolean(isArgocdConfigured(entity))}>
        <Grid item sm={12}>
          <ArgocdDeploymentSummary />
        </Grid>
      </EntitySwitch.Case>
    </EntitySwitch>
  </Grid>
);
~~~

Add deployment lifecycle to the CI/CD content:

~~~tsx
const cicdContent = (
  <EntitySwitch>
    <EntitySwitch.Case if={entity => Boolean(isArgocdConfigured(entity))}>
      <Grid item sm={12}>
        <ArgocdDeploymentLifecycle />
      </Grid>
    </EntitySwitch.Case>
  </EntitySwitch>
);
~~~

The legacy frontend requires registering translations according to the plugin README. Do not import `/legacy` components into the New Frontend System; the two integration models have different lifecycles and extension APIs.

## 12. Reading Deployment Summary and Deployment Lifecycle

The Argo CD frontend plugin provides two views:

| Component | Content |
| --- | --- |
| Deployment Summary | Summary of Applications mapped to the entity, sync/health status, and deployment info |
| Deployment Lifecycle | History of deployments, revisions, and change details from Argo CD data |

Deployment Summary quickly answers whether Applications are synced and healthy. Deployment Lifecycle helps trace revisions, commits, and previous deployments when investigating a breaking change.

The backend plugin also exposes details such as project, namespace, revision SHA, operation phase/message, destination, managed resource count, and history entry count via its action APIs. This data can be leveraged in dashboards or other workflows when authorized.

By default, the frontend deduplicates certain entries in Deployment history to keep the UI concise. If you need to display the full history, configure:

~~~yaml
argocd:
  fullDeploymentHistory: true
~~~

Only enable this when users genuinely need the complete history; a large number of revisions can make the page harder to scan.

## 13. Understanding Sync Status, Health Status, and Operation Phase

Argo CD returns independent status dimensions:

| Field | Examples | Interpretation |
| --- | --- | --- |
| Sync status | `Synced`, `OutOfSync`, `Unknown` | Whether desired state in Git matches live state on the cluster |
| Health status | `Healthy`, `Suspended`, `Progressing`, `Missing`, `Degraded`, `Unknown` | Health evaluation of the resource/Application |
| Operation phase | `Running`, `Succeeded`, `Failed`, `Error` | Status of the most recent sync operation or operation |
| Revision | Git SHA/tag | Source version rendered and tracked by Argo CD |

Examples:

- **Synced + Healthy:** desired state is applied and resources are evaluated as healthy.
- **OutOfSync + Healthy:** the current workload may still be serving traffic, but live state differs from the desired configuration in Git.
- **Synced + Degraded:** the cluster matches desired state, but one or more resources have poor health.
- **OutOfSync + Progressing:** a diff exists and resources are actively changing or have not yet stabilized.
- **Unknown:** Argo CD cannot determine the status; inspect the controller, API, and resource health.

Do not use `Synced` alone as confirmation of a successful deployment. Likewise, do not treat `Healthy` as proof that all business requests are succeeding; Argo CD health checks rely on Kubernetes resource states and configured custom health checks.

## 14. Integrating Multiple Applications and Environments

A single Component can be deployed as multiple Applications—for instance, one Application for the backend, one for a worker, and one for a migration job. A shared selector works when those Applications carry consistent labels:

~~~yaml
metadata:
  annotations:
    argocd/app-selector: 'backstage.io/component=payments-api'
    argocd/project-name: payments
    argocd/instance-name: 'development,staging,production'
~~~

For clear results, establish conventions for labels and Application names:

| Label/field | Example | Purpose |
| --- | --- | --- |
| `backstage.io/component` | `payments-api` | Links the Application to the Catalog Component |
| `environment` | `production` | Distinguishes environments |
| `app.kubernetes.io/instance` | `payments-api-prod` | Identifies the workload instance |
| Argo CD Project | `payments` | Scopes permissions and groups Applications |
| Argo CD instance | `production` | Selects the control plane managing the Application |

Do not rely solely on Application names to infer environments if naming is inconsistent. Label metadata, projects, and instance mappings should be standardized in GitOps repositories or ApplicationSet templates.

## 15. Combining with Argo Rollouts and the Kubernetes Plugin

Argo CD reports GitOps Application status; Argo Rollouts provides advanced rollout details such as canary/blue-green strategies and AnalysisRuns. The Community Argo CD frontend plugin can display Rollouts when integrated with the Kubernetes plugin.

Install and configure the Kubernetes backend plugin, then declare the custom resources:

~~~yaml
kubernetes:
  customResources:
    - group: argoproj.io
      apiVersion: v1alpha1
      plural: rollouts
    - group: argoproj.io
      apiVersion: v1alpha1
      plural: analysisruns
~~~

The ServiceAccount used by the Kubernetes backend needs read permissions on those custom resources. Example minimal ClusterRole for the two resource types:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: backstage-argorollouts-read
rules:
  - apiGroups:
      - argoproj.io
    resources:
      - rollouts
      - analysisruns
    verbs:
      - get
      - list
~~~

To map Rollouts to a Catalog entity, Kubernetes resources need the `backstage.io/kubernetes-id` label matching the entity name or a Kubernetes label selector. To link a Rollout to an Argo CD Application, attach the `app.kubernetes.io/instance` label matching the GitOps Application name.

Example:

~~~yaml
metadata:
  labels:
    backstage.io/kubernetes-id: payments-api
    app.kubernetes.io/instance: payments-api-production
~~~

Do not grant `create`, `update`, `patch`, or `delete` permissions if the portal only displays status. Kubernetes RBAC for the plugin must be restricted to the clusters and resources Backstage needs to observe.

## 16. Using the Argo CD Actions API in Software Templates

The Community Argo CD backend plugin can register actions with the Backstage Actions API. Provided actions include:

| Action ID | Purpose | Characteristics |
| --- | --- | --- |
| `backstage-community-argocd:create-resources` | Creates an Argo CD Project and Application for a repository | Mutating, non-idempotent; requires access control |
| `backstage-community-argocd:argocd:find-applications` | Searches for an Application by name across instances | Read-only, idempotent |
| `backstage-community-argocd:argocd:get-application` | Retrieves details of a single Application | Read-only, idempotent |
| `backstage-community-argocd:argocd:get-revision-details` | Retrieves author, date, and commit message of a revision | Read-only, idempotent |
| `backstage-community-argocd:argocd:list-applications` | Lists Applications by instance, selector, project, or namespace | Read-only, idempotent |

To enable Actions API discovery, configure the plugin source:

~~~yaml
backend:
  actions:
    pluginSources:
      - backstage-community-argocd
~~~

Then inspect the action list at `/create/actions`. Registered actions can also be used in Software Templates according to the input/output schemas published by the backend plugin.

Example template querying an Application:

~~~yaml
steps:
  - id: lookupDeployment
    name: Check Argo CD status
    action: backstage-community-argocd:argocd:get-application
    input:
      instanceName: production
      appName: payments-api
      project: payments

  - id: report
    name: Log result
    action: debug:log
    input:
      message: |
        Application: ${{ steps.lookupDeployment.output.name }}
        Sync: ${{ steps.lookupDeployment.output.syncStatus }}
        Health: ${{ steps.lookupDeployment.output.healthStatus }}
        Revision: ${{ steps.lookupDeployment.output.revision }}
~~~

This example illustrates reading data; verify the output schema of your installed plugin version before use. Do not expose resource creation actions in public templates without restricting owner, project, repository, destination, and execution permissions. In GitOps, prefer creating/updating manifests in Git for Argo CD to reconcile rather than calling APIs to create Applications directly if your organization requires all changes to go through review.

## 17. Credential Security and Argo CD RBAC

Backend tokens are credentials capable of reading or modifying Applications depending on RBAC. Never use an admin account for a read-only portal integration. Create a dedicated identity, restrict projects/applications, and grant only the permissions the plugin requires.

Argo CD supports Project Role tokens bound to an AppProject's policies. Example read-only role for Applications in the `payments` project:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: payments
  namespace: argocd
spec:
  roles:
    - name: backstage-reader
      description: Read deployment state for Backstage
      policies:
        - p, proj:payments:backstage-reader, applications, get, payments/*, allow
~~~

Create an expiring token:

~~~bash
argocd proj role create-token payments backstage-reader --expires-in 24h
~~~

Store the token in a secret manager, inject it into the backend as `ARGOCD_PROD_TOKEN`, and configure it in `app-config.yaml`. The `applications, get` policy is a starting point for project-scoped read-only views; inspect actual API calls and add permissions only if the plugin uses additional resources/actions.

Project Role tokens are scoped by the AppProject's policies. If you need to read across multiple projects, you can create per-project roles/tokens or use a local service account/API token with explicitly restricted RBAC. Tokens without a default expiry can live indefinitely; set expirations, rotation schedules, and revocation procedures.

There are two independent permission layers:

- **`argocd.view.read`** is the Backstage permission controlling who can view the plugin/tab.
- **Argo CD RBAC** determines which Applications the backend credential can read or modify in Argo CD.

Allowing a user to view the tab in Backstage does not automatically grant Argo CD permissions; conversely, a broad backend token does not mean every Backstage user should see that data. Align portal policies with permissions at the data source.

## 18. TLS, Networking, and Multi-Environment Management

The backend must connect to the Argo CD API over HTTPS with trusted certificates. Do not disable TLS verification in production just to bypass certificate errors. If using a private CA, install the CA chain in the runtime/container or configure the appropriate trust store.

Operational principles:

- Allow backend egress only to configured Argo CD hosts.
- Use separate tokens for production, staging, and development.
- Do not share tokens across multiple instances unnecessarily.
- Never log tokens, `Authorization` headers, or sensitive responses.
- Configure reasonable timeouts and retries at the HTTP/proxy layer in high-latency environments.
- Verify DNS, ingress, reverse proxy, and gRPC/HTTP2 requirements for your Argo CD topology.
- If Argo CD enables `applications-in-any-namespace`, configure `namespacedApps` and `argocd/app-namespace` according to your plugin version and deployment setup.
- `localDevelopment: true` is solely for local development per plugin docs; never use it to bypass TLS in production.

With multiple instances, include log fields for instance name, entity reference, and application name to trace failed requests. Avoid surfacing tokens or sensitive internal URLs in the UI when users do not need them.

## 19. Receiving Deployment Events and Notifications

Status polling updates Backstage when users open a page or when the backend queries Argo CD. For events requiring rapid feedback—such as sync succeeded, sync failed, or health degraded—you can integrate Argo CD Notifications to send events to Backstage.

High-level flow:

1. Argo CD Notifications monitors Application state.
2. Triggers identify events to send, such as a completed sync operation or health transitioning to degraded.
3. Templates construct payloads containing only necessary fields like application, project, revision, phase, and timestamp.
4. The notification service posts to Backstage's integration endpoint.
5. Backstage records or routes the event to the appropriate UI/notification system.

Do not treat notifications as the sole source of truth for state. Events can be delayed, duplicated, or dropped in transit; when opening a page, Backstage should still be able to query current state from Argo CD to reconcile. Notifications should include a correlation ID and application identity to avoid updating the wrong entity.

## 20. Integrating Equivalent Tools When Not Using Argo CD

Not every organization uses Argo CD. You can keep the same design principles and swap the data source:

| Tool/source | Data to bring into Backstage | Suggested integration approach |
| --- | --- | --- |
| GitHub Actions | Workflow runs, commits, job results, artifact links | GitHub Actions plugin or backend integration using GitHub API |
| Jenkins | Job/build status, build numbers, console links | Jenkins plugin or custom backend client |
| GitLab CI/CD | Pipelines, stages, jobs, environment deployments | GitLab integration/plugin or custom API client |
| Kubernetes | Workloads, pods, events, rollout state | Kubernetes plugin with read-only RBAC service account |
| Flux CD | Kustomization/HelmRelease reconciliation, source revisions | Flux integration from plugin ecosystem or custom backend module |
| Spinnaker/Octopus/Cloud deploy services | Releases, environments, deployment history | Corresponding plugin or custom backend module |

If no off-the-shelf plugin fits, build a backend integration following this pattern:

1. Identify the source system and which API is the source of truth.
2. Add annotations to Catalog entities to identify the project, pipeline, application, or environment.
3. Store base URLs and credentials in backend configuration/secret manager.
4. Write a backend service that calls the source API, validates responses, and normalizes statuses.
5. Return data via a plugin API or entity card; never call authenticated internal APIs directly from the browser.
6. Apply Backstage permissions and read-only permissions at the source system.
7. Add timeouts, caching, pagination, rate-limit handling, and observability.

Do not use a CI status like `success` to represent runtime deployment state. Clearly label the source and lifecycle stage: Build, Release, GitOps Sync, Kubernetes Health, or Runtime Observability.

## 21. Troubleshooting the Argo CD Integration

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Deployment Summary/Lifecycle not visible | Frontend plugin not installed, entity missing annotations, or user lacks permission | Check plugin registration, annotations, and `argocd.view.read` |
| Backend returns 401 | Token expired/invalid or credential precedence mismatch | Check secrets, instance tokens, and auth config |
| Backend returns 403 | Argo CD RBAC denies reading Application/Project | Check Project Role policy and application object |
| Application not found | Wrong `app-name`, selector, project, namespace, or instance | Match annotations against Argo CD Application labels/spec |
| Entity displays unexpected extra Applications | Selector too broad or project not scoped | Narrow label selector, project, and instance |
| Slow multi-instance queries | `argocd/instance-name` omitted, causing plugin to search all instances | Set `instance-name` explicitly |
| `app-name` does not return all apps | Single-application compatibility limit | Switch to `argocd/app-selector` |
| Wrong app namespace | Confusing Application resource namespace with destination namespace | Check `argocd/app-namespace` vs `spec.destination.namespace` |
| Argo CD tab missing in New Frontend System | Missing plugin or translations module, or permission denied | Check `features` array and permission policy |
| Tab appears but data is empty | Backend cannot find app or API request fails | Check backend logs, Argo CD API, and entity mapping |
| Rollout not displayed | Missing Kubernetes `customResources` or ClusterRole | Check Rollouts/AnalysisRuns API group, version, plural, and labels |
| Deployment history missing entries | Plugin deduplicates history entries by default | Consider `argocd.fullDeploymentHistory: true` |
| Works locally but fails in production | Different TLS CA, network, token, or DNS | Check certificate chain, network policy, and runtime secrets |
| Sync shows succeeded but service is failing | Sync status does not represent health/runtime | Inspect health status, Kubernetes conditions, metrics, and logs |

The investigation order should be: **Catalog entity/annotations → frontend plugin/permissions → backend instance config → token/RBAC → Argo CD API → Application labels/project/namespace → Kubernetes resources**. This separates mapping mistakes from authentication and runtime issues.

## 22. Guided Lab

Integrate Argo CD into the `payments-api` Component in a Backstage development environment:

1. Install the backend plugin and register it in the backend entrypoint.
2. Install the frontend plugin and enable it for the New Frontend System or Classic Frontend System.
3. Create a test Argo CD Project named `payments`.
4. Create a `backstage-reader` Project Role with read-only permissions for Applications in the project.
5. Generate an expiring token, save it in your secret manager, and inject it into the backend runtime.
6. Configure `argocd.appLocatorMethods` with instance name `production` and your test URL.
7. Add `argocd/app-selector`, `argocd/project-name`, and `argocd/instance-name` to `catalog-info.yaml`.
8. Register the Component and verify the plugin locates the right Application.
9. Open Deployment Summary and Deployment Lifecycle; inspect sync status, health status, and revisions.
10. Trigger an `OutOfSync` or `Degraded` Application state in the lab environment to read the status meanings accurately.
11. If needed, enable Kubernetes plugin custom resources to observe Argo Rollouts/AnalysisRuns.
12. Verify that a user without `argocd.view.read` does not see the tab and the backend token has no write/sync privileges.
13. Test an expired token or wrong instance URL to observe 401/network errors, then restore.
14. Revoke the test token and confirm the backend can no longer access Argo CD with it.

Verification log:

| Item | Result to verify | Notes |
| --- | --- | --- |
| Backend plugin | Backend starts and mounts plugin cleanly | ... |
| Frontend plugin | Deployment tabs appear on the right entity | ... |
| Entity mapping | Selector/app name points to the exact Application | ... |
| Instance mapping | Correct Argo CD instance is queried | ... |
| Authentication | Token reads API without leaking to frontend/logs | ... |
| Authorization | User permissions and Argo CD RBAC enforced | ... |
| Sync/health | Both independent statuses understood and displayed properly | ... |
| Lifecycle | Revisions and history match Argo CD UI/API | ... |
| Multi-instance | Staging/production data is not mixed | ... |
| Rollouts (if enabled) | Rollouts and AnalysisRuns are read properly | ... |
| Revocation | Test token is revoked | ... |

## 23. Production Checklist

Before promoting the deployment integration to a production developer portal, verify:

- [ ] Clearly chosen Community, Roadie, or custom integration; packages and annotation contracts are not mixed.
- [ ] Frontend and backend plugins are compatible with the pinned Backstage version.
- [ ] Backend connects to Argo CD over HTTPS with verified certificates.
- [ ] `argocd.appLocatorMethods` declares accurate instance URLs and logical names.
- [ ] Each instance has its own credentials stored in a secret manager.
- [ ] Tokens have expiry/rotation/revocation; admin accounts are not used for read-only integration.
- [ ] Argo CD RBAC scopes projects/applications and grants only necessary permissions.
- [ ] `argocd.view.read` and `catalog.entity.read` are configured according to user policy.
- [ ] Catalog entities use either `argocd/app-selector` or `argocd/app-name`, never both.
- [ ] `argocd/instance-name`, `argocd/project-name`, and `argocd/app-namespace` are used with their exact meanings.
- [ ] Label selectors align with Argo CD Application labels.
- [ ] Team understands differences between Sync Status, Health Status, Operation Phase, and CI status.
- [ ] Deployment history is configured appropriately without overloading the UI.
- [ ] Argo Rollouts/Kubernetes integration is enabled only when needed and uses a read-only ClusterRole.
- [ ] Actions API enables write/create-resource actions only for authorized groups.
- [ ] Frontend/browser never receives Argo CD tokens or calls admin APIs directly.
- [ ] Backend implements timeouts, safe logging, metrics, and connection/API error alerts.
- [ ] Multi-instance mappings avoid scanning all instances when an entity's environment is known.
- [ ] Tested 401, 403, app-not-found, bad selector, and TLS/network failure cases.
- [ ] Procedures exist for leaked-token response, credential revocation, and periodic access reviews.
- [ ] For tools other than Argo CD, statuses are labeled clearly by source and lifecycle stage.

Learners complete the **DevOps Integrations — Connecting Deployment Information from Argo CD or Equivalent Tools** topic when they can install frontend/backend plugins, configure multiple Argo CD instances, map Catalog entities to Applications via annotations, interpret sync/health/lifecycle accurately, enforce read-only access, and extend to Rollouts or other CI/CD systems. This lays the foundation for **DEVOPS_BACKSTAGE** to deliver a unified, traceable, and access-controlled deployment view inside the developer portal.

## References

- [Backstage Community — Argo CD Frontend Plugin README](https://github.com/backstage/community-plugins/blob/main/workspaces/argocd/plugins/argocd/README.md)
- [Backstage Community — Argo CD Backend Plugin README](https://github.com/backstage/community-plugins/blob/main/workspaces/argocd/plugins/argocd-backend/README.md)
- [Backstage Community — Argo CD Plugin Workspace](https://github.com/backstage/community-plugins/tree/main/workspaces/argocd)
- [Argo CD — API Documentation and Authentication](https://argo-cd.readthedocs.io/en/stable/developer-guide/api-docs/)
- [Argo CD — RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)
- [Argo CD — User Management and Project Role Tokens](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/)
- [Argo CD — Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)
- [Argo CD — Projects and Project Roles](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)
- [Backstage — Permission Framework](https://backstage.io/docs/permissions/overview/)
