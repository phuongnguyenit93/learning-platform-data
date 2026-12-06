# Organizing Manifests by Application, Environment, and Owner

A Kubernetes cluster can contain hundreds of Deployments, Services, ConfigMaps, Secrets, Ingresses, NetworkPolicies, and custom resources. If all manifests live together in a single directory or are manually copied between `dev`, `staging`, and `prod`, it becomes very difficult to answer three fundamental operational questions: **which application does this resource belong to, which environment is it deployed in, and who is responsible when a change or incident response is needed?** When configurations lack organization, a seemingly minor change to a Pod label, Service parameter, or access permission can disrupt multiple workloads.

This lesson belongs to the **Manifest Management** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. Within the scope of orchestrating Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling, manifest organization must help both Kubernetes and humans maintain the **desired state**: identifying the authoritative configuration source, introducing intentional differences across environments, controlling change permissions, and recovering safely. This lesson covers the principles, repository structures, and Kustomize examples, while connecting them to Helm, GitOps, and review/deployment workflows.

## 1. Three Dimensions of Manifest Organization

A manifest is not just a YAML file. It is the declarative definition of a **managed object** in a system that has a controller, namespace, cluster, and responsible owner. When organizing a repository, at least three dimensions must be represented:

| Dimension | Question to Answer | Example | Risk if Unclear |
| --- | --- | --- | --- |
| **Application / workload** | Which business capability does this set of resources serve? | `checkout`: Deployment, Service, ConfigMap, HPA, PDB, NetworkPolicy | Not knowing which resources must be changed or rolled back together |
| **Environment / target** | Which cluster/namespace and policies does this configuration run in? | `dev`, `staging`, `prod`; different regions, clusters, or node pools | Copying production config into dev or deploying to the wrong namespace/cluster |
| **Ownership** | Which team edits, approves, and is on-call for incidents? | `team-checkout` owns the workload; platform owns namespaces/CNI/CSI | No accountability, overly broad permissions, unreviewed changes |

These three dimensions do not replace one another. One team may own multiple applications; the same application may run in multiple environments; each environment may host multiple teams. **Do not treat a namespace, folder, or a single `owner` label as sufficient proof of all three dimensions.**

### Model from Git to Cluster

```mermaid
flowchart TD
    A[Application and configuration contract] --> B[Base manifest or chart]
    B --> C[Environment-specific overlays or values]
    D[Team owner and CODEOWNERS] --> E[Review, CI, and approval]
    C --> E
    E --> F[Approved Git commit/revision]
    F --> G[Pipeline or GitOps reconciler]
    G --> H[Target cluster and namespace]
    H --> I[Deployment, Service, policies, and dependencies]
    I --> J[Observe actual state]
    J -->|Feedback, fix authoritative source| A
```

Git or a managed configuration repository is where **deployment intent** is recorded. The Kubernetes API stores objects and their running state; a GitOps controller or pipeline applies the intent from Git to the cluster. If an operator edits an object directly with `kubectl edit` without updating the authoritative source, the change may be overwritten by GitOps or create **configuration drift** that is hard to investigate.

## 2. Application Boundaries: Grouping What Changes Together

A group of resources should be organized around the **application lifecycle**: image releases, configuration changes, testing, rollbacks, availability measurement, and owner identification. For example, the `checkout` service may include:

- Deployment or StatefulSet running the main process, Service, and routing resources (Ingress/Gateway/HTTPRoute if used).
- ConfigMap, Secret references, ServiceAccount, and RBAC that the application actually needs.
- HPA, PDB, resource requests/limits, topology spread, and probes aligned with availability targets.
- NetworkPolicy for required traffic flows; PVC/volumes or references to databases and dependent systems.
- Alerts, dashboards, and instrumentation configuration if organizational processes treat them as deployment components of the application.

**Do not bundle everything into the same package just because they reside in the same namespace.** CRDs, CNI, CSI, StorageClass, shared admission webhooks, shared ClusterRoles, and cluster-wide governance policies typically belong to the platform team. Conversely, a resource such as `HTTPRoute` serving `checkout` specifically may belong to the application team, but requires a clear contract with the platform-managed Gateway.

A useful rule of thumb is that a *deployment unit* should be small enough for independent review and rollback, yet complete enough that critical configuration parts are not omitted. For example, a Service and Deployment changing selectors must be verified in the same change or in a coordinated release sequence; splitting them into two disconnected repositories can cause missing endpoints.

### An Ownership Matrix Should Be Explicitly Documented

| Resource or Responsibility | Typical Primary Owner | Needs Coordination With |
| --- | --- | --- |
| Application Deployment, Service, ConfigMap | Application team | Platform, SRE, QA |
| Application-specific ServiceAccount and Role/RoleBinding | Proposed by application team; approved by security/platform per policy | Security, namespace owner |
| Application PDB, HPA, requests, scheduling constraints | Application team owning the SLO; platform reviews capacity | SRE / cluster autoscaling |
| Namespace, ResourceQuota, LimitRange, Pod Security admission | Platform or environment governance team | Application teams, security |
| Shared CRDs and controllers, CNI/CSI, CoreDNS | Platform / operator owner | Teams consuming those resources |
| Shared Gateway/listeners and public DNS | Platform / network owner | Application teams, security |
| Data backups and secret store | Data owner or security/platform as agreed | Application team, DR owner |

There is no single matrix that fits every organization. What matters is that each resource type has **someone who decides, someone who approves, and someone responsible during incidents**. These authorities must be enforced through review mechanisms, IAM/RBAC, and runbooks—not merely through folder names.

## 3. Choosing Repository Structure Based on Change Boundaries

There are two common models:

| Model | Benefits | Drawbacks and When to Consider |
| --- | --- | --- |
| **Multi-application config monorepo** | Full view of the environment, shared validation tooling, easier cross-service change reviews | Large repository; requires CODEOWNERS and path-filtering pipelines to prevent teams from interfering outside their scope |
| **Application repo + environment/cluster repo** | Teams develop applications independently; platform controls which revision is deployed to each environment | Links between application artifacts, charts/overlays, and deployment repositories must be clearly managed |

There is no technical requirement forcing every team to use a single monorepo or every application to have a separate repo. Choose based on **the number of owner teams, release cadence, compliance requirements, and deployment tooling**, then apply it consistently.

### Reference Structure Using Kustomize

```text
k8s/
  apps/
    checkout/
      base/
        deployment.yaml
        service.yaml
        kustomization.yaml
      overlays/
        dev/
          kustomization.yaml
        staging/
          kustomization.yaml
        prod/
          kustomization.yaml
    catalog/
      base/
      overlays/
  platform/
    namespaces/
      dev/
      staging/
      prod/
    shared-controllers/
    cluster-policies/
  clusters/
    dev-cluster/
      apps/
    prod-cluster/
      apps/
.github/
  CODEOWNERS
```

Purpose of each directory area:

- `apps/<app>/base`: shared application configuration; must not contain environment-specific hostnames, credentials, or node names.
- `apps/<app>/overlays/<env>`: **intentional differences** in replicas, image revisions, resources, endpoints, or policies per environment.
- `platform/`: foundation resources whose lifecycle and owner differ from applications; must define clear dependencies so applications are not applied before namespaces/operators are ready.
- `clusters/<cluster>`: declares **what is deployed to the exact cluster**, such as GitOps Applications/Kustomizations referencing permitted overlays.
- `.github/CODEOWNERS`: maps paths to groups authorized to review per repository workflow. This filename is an example for Git platforms supporting CODEOWNERS; other platforms have equivalent mechanisms.

**Do not confuse directory paths with Kubernetes namespaces.** `apps/checkout/overlays/prod` does not automatically make `kubectl apply` target production; the cluster/context and namespace in the configuration or reconciler determine the destination. Therefore, specify the target explicitly in deployment configuration and verify before applying.

## 4. Designing the Base: Declaring the Application's Stable Contract

Consider an HTTP service `checkout` whose container listens on port `8080` and serves readiness at `/ready`. The image names and hostnames below are **illustrative data**, not pre-existing infrastructure.

File `k8s/apps/checkout/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/part-of: commerce
    app.kubernetes.io/component: api
    platform.example.com/owner: team-checkout
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: checkout
        app.kubernetes.io/part-of: commerce
        app.kubernetes.io/component: api
        platform.example.com/owner: team-checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/commerce/checkout:v1.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 256Mi
```

File `k8s/apps/checkout/base/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/part-of: commerce
    platform.example.com/owner: team-checkout
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/component: api
  ports:
    - name: http
      port: 80
      targetPort: http
```

File `k8s/apps/checkout/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
```

`spec.selector.matchLabels` in the Deployment **must match** the Pod template. The Service selector must also match Pod labels for an EndpointSlice to exist. Do not put `environment=dev` in the base selector and then patch it arbitrarily to `prod`: a Deployment selector is essentially **immutable** after creation, and unsynchronized changes can cause the Service to lose endpoints. The base favors **stable** identifying labels, while namespaces and environment differences are declared via overlays.

When using image tags, remember that tags can be overwritten in a registry. Production operations should **pin images by digest** and manage promotion via reviewed commits; this lesson uses tags for readability. The resources in this example do not yet include all production controls such as liveness probes, securityContext, topology spread, PDB, and NetworkPolicy; those must be added according to SLO, security, and specific workload needs rather than copying default settings blindly.

## 5. Overlays: Declaring Differences Between dev, staging, and prod

Kustomize combines the **base** with adjustments in overlays without duplicating the entire Deployment/Service. For example, each environment runs in a separate namespace created by the platform with distinct RBAC and quotas.

File `k8s/apps/checkout/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
namespace: checkout-dev
replicas:
  - name: checkout
    count: 1
images:
  - name: registry.example.com/commerce/checkout
    newTag: v1.4.2
```

File `k8s/apps/checkout/overlays/prod/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
namespace: checkout-prod
replicas:
  - name: checkout
    count: 4
images:
  - name: registry.example.com/commerce/checkout
    newTag: v1.4.1
```

`staging` can use a similar overlay with namespace `checkout-staging`, replicas, and a tested image revision. **`namespace:` in Kustomize does not automatically create the Namespace**: Namespace, ResourceQuota, RoleBinding, NetworkPolicy, and Pod Security policy manifests can be managed/deployed beforehand by the platform with explicit dependencies. Do not implicitly apply the same overlay to multiple clusters if policies or environment data differ.

Inspect the build output without modifying the cluster:

```bash
kubectl kustomize k8s/apps/checkout/overlays/dev
kubectl kustomize k8s/apps/checkout/overlays/prod
```

The rendered output should contain `Deployment` and `Service` with their corresponding namespaces; the dev Deployment has `replicas: 1`, prod has `replicas: 4`, and the image is updated per overlay. In this example, the two environments use different tags to illustrate **promotion order**; in actual deployments, prefer promoting the **same tested image digest** across dev → staging → prod rather than rebuilding images with different contents for each environment.

### Classifying Allowed and Undesirable Differences

| Attribute | Sensible Organization | Warning |
| --- | --- | --- |
| `replicas`, HPA min/max | Overlay based on traffic and SLO | Do not set production replicas so low that PDB blocks node drains |
| CPU/memory requests/limits | Overlay when node capacities differ | Maintain a verifiable baseline and avoid conflicting patches |
| Image revision | Pin digest or release ID per target/overlay | Using the `latest` tag loses determinism of what is running and breaks rollback |
| Hostname, Ingress/Gateway routes | Each environment has an explicit FQDN/LB | Do not put production hostnames in dev/test |
| Non-secret ConfigMap | Shared structure in base, differing values in overlay | Avoid manually editing rendered data on the cluster |
| Secret reference | Secret/ExternalSecret name and access per environment | **Never commit** plaintext credentials into overlays |
| PDB, topology, NetworkPolicy | Parameters per availability and network boundaries | Staging/prod need sufficient replicas and real network flow testing |
| StorageClass, PVC, node affinity | Overlay when underlying infrastructure differs | Do not pin a `volumeHandle` or node name from one cluster to another |

Not every environment differs in **every field**. Differences must have a clear reason: scale, endpoints, isolation, security, or resource allocation. An overlay containing nearly the entire original YAML copied repeatedly indicates that the benefits of base/patch are being lost.

## 6. Establishing Ownership via Metadata, CODEOWNERS, and Execution Permissions

You need **at least three consistent yet independent layers of ownership**:

1. **Metadata on objects:** helps locate and group resources during incident response and cost allocation.
2. **Review/merge permissions in the repository:** governs who can edit desired state and who approves critical changes.
3. **Deployment/operational permissions in the cluster:** RBAC, pipeline/GitOps service accounts, admission policies, and namespace boundaries.

### Standard Labels and Organizational Labels

Kubernetes recommends the common `app.kubernetes.io/*` label set:

| Label | Typical Meaning |
| --- | --- |
| `app.kubernetes.io/name` | Application name, e.g., `checkout` |
| `app.kubernetes.io/instance` | Identity of a specific installation/release when distinguishing multiple instances |
| `app.kubernetes.io/component` | Component role such as `api`, `worker`, `database` |
| `app.kubernetes.io/part-of` | Larger system name, e.g., `commerce` |
| `app.kubernetes.io/version` | Application version for observability; does not replace image digest |
| `app.kubernetes.io/managed-by` | Management tool, e.g., Helm or a GitOps controller depending on deployment mechanism |
| `platform.example.com/owner` | **Custom label** mapping the on-call operations team; only use domain prefixes owned by the organization |

An owner label is **descriptive metadata**, not an authorization mechanism. Label values can be modified by anyone permitted to edit the object; do not use them as an authorization boundary in place of RBAC. Likewise, do not assume `app.kubernetes.io/managed-by` proves GitOps is currently the owner: inspect the actual controller and tooling. If you want to store long runbook URLs, pager links, or cost center IDs, consider organization-defined annotations with appropriate security rules; avoid placing personal data or secrets in labels or annotations.

Example for quickly finding Deployments with an agreed owner:

```bash
kubectl get deployments -A -l platform.example.com/owner=team-checkout
kubectl -n checkout-prod get pods \
  -l app.kubernetes.io/name=checkout -o wide --show-labels
kubectl -n checkout-prod get svc -l app.kubernetes.io/name=checkout
```

If an object lacks an owner label, treat that as a signal to investigate its **management source**; never delete an object merely because a label is missing. Third-party systems use different labels; map owners according to platform documentation.

### CODEOWNERS and Path Reviews

Illustrative `.github/CODEOWNERS` example (team names must exist and have appropriate permissions in your actual Git platform):

```text
/k8s/apps/checkout/              @org/team-checkout
/k8s/apps/catalog/               @org/team-catalog
/k8s/platform/                   @org/platform
/k8s/clusters/prod-cluster/      @org/platform @org/sre
```

CODEOWNERS is only effective when **branch protection/required reviews** are enabled and teams/users have review permissions. It does not stop someone with `cluster-admin` privileges from running `kubectl edit` outside Git. For cross-team changes (for example, `checkout` modifying a route on a shared Gateway), reviews are needed from both the application owner and platform/network owners, even if the changed file resides under a single team's directory.

Link a service catalog (or service registry) entry to `app`, Git path, environments, SLOs, on-call rotation, dependencies, release pipeline, and rollback documentation. This operational contract ensures incidents such as `Service has no endpoints` are routed to the right team quickly.

## 7. Ownership of Namespaces, Cluster-Scoped Resources, and Dependency Order

A Namespace is a naming and authorization boundary in Kubernetes, **not absolute security isolation**. Two namespaces in the same cluster may still share nodes, the control plane, and certain network paths; NetworkPolicy enforcement depends on the CNI and actual policies. When production demands strong isolation, separate clusters or accounts may be needed alongside namespaces, IAM, network policies, and quotas.

### Namespaced vs. Cluster-Scoped Resources

| Group | Examples | Ownership Rules |
| --- | --- | --- |
| Namespaced workload | Deployment, Service, ConfigMap, Secret, RoleBinding, NetworkPolicy, PVC | Application team within an authorized namespace, with required reviews based on risk level |
| Cluster-scoped foundation | Namespace, Node, StorageClass, ClusterRole/Binding, CRD | Platform/security must manage or co-approve because changes affect multiple namespaces |
| Cross-namespace routing | Gateway, HTTPRoute, ReferenceGrant in Gateway API when used | Clearly separate route owner and listener owner; allow references only per policy |
| Shared operator | cert-manager, external-secrets, policy engines, and CRDs | Platform manages operator lifecycle; application teams manage their own CRs per contract |

Example dependency steps:

```mermaid
flowchart LR
    A[Platform: namespace, RBAC, and policies] --> D[Application: Deployment and Service]
    B[Platform: CRD, operator, and webhook] --> E[Application: custom resources]
    C[Platform: CNI, CSI, Gateway] --> D
    D --> F[Ingress or HTTPRoute and Service discovery]
    E --> F
    F --> G[Verify readiness, endpoints, and SLOs]
```

If GitOps creates a custom resource before the CRD or webhook exists, reconciliation may fail. If a PVC appears before CSI/StorageClass is operational, Pods may remain Pending. Therefore, directory organization must be paired with **deployment ordering and health dependencies**, not just neat naming. Flux Kustomizations have `dependsOn`; Argo CD can organize Applications, sync waves, and phases as appropriate. Do not rely solely on alphabetical ordering of YAML files as your orchestration mechanism.

### Avoiding Two Sources Writing the Same Object

When Helm, Kustomize, GitOps, and manual operations attempt to write to the same Deployment, field ownership and reconciliation can conflict. Define one **authoritative source per object** and a clear ownership handover process. With server-side apply, `managedFields` and the field manager help identify which actor manages which fields, but they do not replace policy defining which team holds decision-making authority.

## 8. Managing ConfigMaps, Secrets, and Out-of-Cluster Dependencies

A well-organized manifest repository **never stores plaintext credentials** for convenient copying between environments. Manifests may reference a Secret name, but Secret data should originate from a secret management system or organization-approved encryption tool. Kubernetes `Secret` base64 **is not encryption**; committing base64 `data:` to public Git still exposes the contents.

Common approaches:

- **External Secret integration:** Secrets are synced from a secret manager using an environment-specific identity with access controls and rotation.
- **Encrypted manifests:** SOPS, Sealed Secrets, or an approved mechanism; decryption permissions and keys must be separated—never commit private keys alongside encrypted data.
- **Runtime identity instead of static credentials:** ServiceAccounts and workload identity/OIDC to access dependencies, reducing long-lived passwords in files.

Example of a Deployment referencing a Secret **already created in the same namespace**:

```yaml
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: checkout-db
        key: password
```

This is a **snippet** inside `containers[]`, not a standalone manifest. If the `checkout-db` Secret does not exist yet or lacks the `password` key, the container may fail to start as expected; inspect Pod events instead of putting a temporary password into a ConfigMap. Secret names can be identical across namespaces, but their values, permissions, backends, and rotation must differ by environment.

### ConfigMaps Are Not Necessarily Harmless Data

A ConfigMap can hold production endpoints or real bucket names. Copying a production ConfigMap verbatim to dev can cause test applications to affect unintended external systems. Check FQDNs, URLs, regions, queue topics, buckets, feature flags, and webhook callbacks. A good rule: **the base keeps the configuration contract structure, overlays/secret integrations select environment-appropriate values**, and CI validates that production endpoints are disallowed in non-prod environments.

## 9. Kustomize, Helm, and GitOps: Separating Tool Responsibilities

| Tool / Mechanism | Primary Role | What to Avoid |
| --- | --- | --- |
| **Kustomize** | Composes resources, patches, images, and namespaces from base/overlays | Overlays stacking too many patches or using unstable selectors |
| **Helm** | Packages charts, templates configurations, and manages releases via values | Copying identical charts, hardcoding Secrets in values, omitting version pins |
| **Argo CD / Flux** | Watches Git/OCI/Helm and reconciles desired state onto the cluster | Letting multiple Applications/Kustomizations own the same resource or enabling prune without guardrails |
| **CI/CD** | Builds images, validates manifests, proposes/promotes versions, records results | Mixing dev/prod deploy permissions, applying unreviewed builds, generating non-reproducible configs |

Helm and Kustomize are **two ways to generate manifests**; GitOps is **a way to operate reconciliation**. You can use a Helm chart with `values-dev.yaml`/`values-prod.yaml`, Kustomize overlays, or an intentionally designed combination. There is no need to wrap multiple layers just because all tools are popular. What matters is that **rendered output is inspectable, consistent, and traceable to a Git revision**.

### Helm by Environment, If Your Organization Chooses Helm

An alternative layout could be:

```text
charts/checkout/
  Chart.yaml
  values.yaml
  templates/
environments/
  dev/checkout-values.yaml
  staging/checkout-values.yaml
  prod/checkout-values.yaml
```

```bash
# Lint the chart and render before releasing.
helm lint charts/checkout
helm template checkout charts/checkout \
  --namespace checkout-prod \
  -f environments/prod/checkout-values.yaml
```

Per-environment values files should contain only **non-secret values and references to Secrets**, unless data is encrypted/securely managed in the pipeline. Keep chart version, application image digest, and values revision traceable in release reports; `helm template` succeeding does not guarantee the target schema/API server will accept the objects or that webhooks are ready.

### GitOps and `prune` Require Very Clear Ownership

A GitOps reconciler can automatically recover drift, but it can also **delete resources that disappear from the source** if prune/delete is enabled. Moving a manifest from one directory to another in a single PR may be interpreted as *deleting from the old application and recreating in the new application* if identity changes or ownership scope is split. For PVCs, Namespaces, CRDs, and stateful resources, carefully review retention/finalizer/prune policies and migration strategies.

Never place the same `apps/v1 Deployment/checkout` object in the same namespace under two GitOps Applications: the two reconcilers may continuously overwrite each other's replicas, images, or annotations. Manage handovers with a sequential plan, diff evidence, and explicit deletion policies.

## 10. Validating Manifests from Local to API Server

File organization is effective when the team can **automatically verify** from a commit before cluster state changes. Multiple validation gates with distinct goals should be in place:

| Gate | Purpose | Example |
| --- | --- | --- |
| YAML parse / schema | Catch syntax, wrong field types, indentation errors | YAML parser, kubeconform with matching version schema |
| Render | Ensure Kustomize/Helm produces expected resources, namespaces, images, and replicas | `kubectl kustomize` or `helm template` |
| Policy / ownership | Block privileged Pods, `latest` tags, missing resource requests, missing owners, or production endpoints | Admission / policy-as-code, OPA/Conftest or equivalent tools |
| API dry-run | Validate against target API server, schema/admission under appropriate conditions | `kubectl apply --dry-run=server -k ...` |
| Diff | Show fields to be modified or objects to be deleted before acceptance | `kubectl diff -k ...`, GitOps diff |
| Smoke test | Measure deployment outcome: Pod Ready, Service endpoints, requests, and errors | `kubectl rollout status`, EndpointSlice, and functional tests |

Example of a **read-only or dry-run** sequence from a machine with kubeconfig, once the dev cluster context is confirmed:

```bash
kubectl config get-contexts
kubectl --context dev-cluster get namespace checkout-dev

# Render manifests from the dev overlay; does not call the API server.
kubectl kustomize k8s/apps/checkout/overlays/dev

# Server-side dry-run: sends validation request to the dev API server.
kubectl --context dev-cluster apply --dry-run=server \
  -k k8s/apps/checkout/overlays/dev

# Diff between target manifests and dev cluster state.
kubectl --context dev-cluster diff \
  -k k8s/apps/checkout/overlays/dev
```

**The commands above are examples**—do not run them blindly against a real environment. `kubectl diff` typically returns exit code `1` when differences exist, which differs from connection or validation failures. Server-side dry-run still accesses the API and admission webhooks, so it requires RBAC; the environment must configure webhooks appropriately for dry-run. Running dry-run on the **current dev cluster does not prove** compatibility with a different target Kubernetes version. Custom resources require corresponding CRDs/schemas and webhooks in the test environment.

When deploying via GitOps, prefer validating and merging Pull Requests and letting the reconciler sync. Avoid running manual `kubectl apply -k` concurrently on resources managed by a reconciler, except during an approved emergency procedure followed by updating Git.

### Automated Checks to Run in CI

1. Ensure every overlay renders cleanly, with no duplicate objects sharing the same GVK/namespace/name in a target.
2. Check required labels and annotations, verify owner mappings exist, and validate image pinning/release provenance.
3. Validate namespace/cluster destinations against an allowlist and restrict GitOps service account permissions.
4. Inspect sensitive diffs: RBAC, NetworkPolicy, PVC/PV, Service selectors, PDB, Ingress/Gateway, and CRDs/webhooks require review from the corresponding teams.
5. Block plaintext Secrets, production URLs in non-prod, overly broad permissions (`cluster-admin`) outside approved exceptions, and drift lacking an authoritative source.
6. When releasing to production, verify health/rollout/endpoints and have a rollback plan based on tested image/config revisions.

## 11. Promoting Across Environments Without Creating Configuration Drift

A good strategy does not make **dev and prod** completely identical: they can differ in replicas, quotas, or domains. However, they must use the **same application contract and the same build artifact** when a release is promoted. For example:

```mermaid
flowchart LR
    A[Build one image and record digest] --> B[PR updates dev overlay]
    B --> C[Test deploy, DNS, Service, readiness]
    C --> D[PR updates staging overlay with same digest]
    D --> E[Integration and load/security tests]
    E --> F[Approve prod overlay with same digest]
    F --> G[Canary/rollout and observe SLOs]
    G --> H[Close release, archive manifest revision]
```

A release record should capture at minimum the Git commit/config revision, image digest, chart version if using Helm, target namespace/cluster, approver, and test results. During rollback, revert to a **specific known-good revision/config**—do not guess that changing tag `v1.4.2` to `latest` will restore the previous state.

For stateful workloads, rolling back image/config does not necessarily roll back database schemas. Migrations require backward-compatible plans or two-step rollouts. For Services/selectors and NetworkPolicies, ensure both old and new Pods maintain valid traffic paths during transitions.

## 12. Practical Scenarios

### Scenario A — Service Has No EndpointSlice After a Label Change

**Context:** The checkout team changed `app.kubernetes.io/component: api` to `web` in the dev overlay's Pod template, while the Service still selects `component: api`. New Pods are Ready and the Service still exists, but there are no Ready endpoints.

**Analysis:** The Service selector and Pod labels do not match. Patching only one part of the manifests broke the contract between Deployment and Service; Kubernetes does not guess which Pods should be selected.

**Resolution:** Render the overlay and compare Service `spec.selector` with `spec.template.metadata.labels` and current Pods; fix the configuration source in the same PR, verify EndpointSlice and requests through the Service. If changing a Deployment selector, remember selectors are immutable and require a migration plan, not merely a patched `kubectl apply`.

### Scenario B — Dev Connects to the Production Database by Mistake

**Context:** The base contains ConfigMap `DATABASE_HOST=postgres.prod.internal`; the dev overlay only overrides replicas and image. Upon deployment, dev Pods become ready and start writing data to production.

**Analysis:** Environment-specific values leaked into the base. The dev namespace does not prevent a Pod with valid credentials and network reachability from accessing the production database; this scenario risks mutating real data.

**Resolution:** Stop traffic/side effects per incident procedure, isolate egress/IAM, assess impact, and split ConfigMaps/Secrets by environment. Add CI checks banning production endpoints in non-prod and test permissions so non-prod can only write to test DBs. Never treat Pod Ready as proof that configuration is correct.

### Scenario C — Two Teams Manage the Same ClusterRole

**Context:** Both `checkout` and `catalog` repositories contain a `ClusterRole/shared-reader` manifest with different rules. Two GitOps pipelines with auto-sync enabled repeatedly overwrite the resource.

**Analysis:** This is an **ownership conflict** on a cluster-scoped resource. Owner labels or repository paths do not create exclusive write boundaries at the API server.

**Resolution:** Assign a platform owner for the shared ClusterRole or split into namespaced Roles matching actual permissions. Hand over via PR and clear sync ordering, inspect audit logs/`managedFields`, and verify least-privilege RBAC. Never grant `cluster-admin` to both pipelines just to "avoid errors."

### Scenario D — Production Promotion Pulls an Untested Image

**Context:** Dev used tag `v1.4.2`, staging was tested, but production rebuilt the image with the same tag from a different branch. The running production build has a different digest than staging, even though manifests display the same version.

**Analysis:** A tag name does not prove the artifact bytes are identical; the pipeline broke the *build once, promote many* chain of evidence. Rollback is also difficult because the registry tag can change.

**Resolution:** Record and pin immutable image digests, promote the exact same digest across overlays via reviewed PRs, verify actual runtime digests on Pods post-rollout, and store provenance and release records. Separate environment scaling changes from binary changes where possible.

### Scenario E — GitOps Deletes PVC When Moving Application to a New Repo

**Context:** A team moves StatefulSet and PVC manifests from an old GitOps Application to a new Application. Prune remains enabled in the old location; the resources disappear from the old source, so the tool prepares to delete the objects, potentially affecting data depending on the reclaim policy.

**Analysis:** Changing folders or owners is not just a Git rename if reconcilers treat it as a change to the managed object set. Deleting PVCs/PVs can have far less recoverable impact than deleting a stateless Deployment.

**Resolution:** Pause the handover plan, inspect prune/delete policies and PV reclaim policies, back up data, define explicit ownership transfer steps, and only then execute. Check diffs of both old and new Applications; never delete finalizers or force `DELETE` a PVC just to rush a migration.

## 13. Project Implementation Checklist

| Item | Acceptance Criteria Before Merge or Deploy |
| --- | --- |
| Identification | Every workload has a clear app name, component, owner, namespace, and target environment |
| Source of truth | Every object has one managed configuration source and one primary deploy/reconcile flow |
| Repository | Shared configuration in base, environment differences in overlays/values; platform resources separated by owner |
| Ownership | CODEOWNERS/required reviews, service catalog, runbooks/on-call, and sensitive-change approvers defined |
| IAM/RBAC | Pipeline, team, and ServiceAccount permissions follow least privilege; owner labels are not used for authorization |
| Namespace/cluster | Environments cannot use the wrong context, hostname, or namespace; production boundaries match risk level |
| Config/Secret | No plaintext secrets in Git; URLs, credentials, and secret backends match the environment |
| Render and schema | Kustomize/Helm renders cleanly, schema/CRD/admission are compatible with target, no duplicate resources |
| Diff | Selectors, PDBs, routing, NetworkPolicies, quotas, RBAC, PVC/CRDs, and prune candidates reviewed |
| Rollout | Pod Ready count, EndpointSlices, real requests, and SLOs pass; image digest/revision traceable |
| Recovery | Rollback/config revision, data backups, retention/finalizers, and ownership transfer plans rehearsed |

### Common Mistakes

- **Separating applications by namespace alone:** platform resources or shared controllers have cluster scope and different owners.
- **Copying full YAML from dev to prod:** easily carries over wrong credentials, endpoints, replicas, storage, or security policies.
- **Putting environment labels into immutable selectors without a plan:** can cause Deployment immutable-field errors or make Services lose endpoints.
- **Treating CODEOWNERS as RBAC:** Git reviews do not automatically grant or restrict operational permissions in Kubernetes.
- **Committing base64 Secrets to Git:** base64 can be decoded directly and is not secret protection.
- **Letting Helm, GitOps, and kubectl edit the same object:** leads to drift, field conflicts, and hard-to-trace incidents.
- **Enabling prune without classifying stateful data:** moving files can trigger deletion of PVCs/Namespaces or shared resources.
- **Checking YAML parse only:** still misses wrong namespaces, removed APIs, webhook rejections, selectors, images, or runtime permissions.
- **Using mutable image tags for promotion:** staging and prod can run different code while showing the same tag name.

### Self-Check Questions

1. Why must **application**, **environment**, and **owner** be distinguished when managing manifests? Does a Namespace alone fully express all three dimensions?
2. Which resources of `checkout` belong in `apps/checkout/base`, and which belong in `platform`?
3. What is the purpose of Kustomize `base` and `overlays`? Why should you avoid copying full Deployment YAML into each environment?
4. If a Service selector does not match the Pod template, which resources and fields will you inspect to find the root cause?
5. Which two different problems do `platform.example.com/owner` and `CODEOWNERS` solve? Can they replace RBAC?
6. Why is `kubectl kustomize` succeeding not enough to guarantee deployment on the target Kubernetes API server?
7. When migrating a StatefulSet/PVC from one GitOps Application to another, what prune/retention policies must be checked?
8. What is *build once, promote many*, and why are image digests more reliable than mutable tags?
9. Why should the `dev` namespace not be treated as an absolute barrier preventing an application from calling a production database?
10. If an operator requires a CRD before creating custom resources, how should the repository and sync flow express that dependency?

### Official References

- [Kubernetes — Configuration Best Practices](https://kubernetes.io/docs/concepts/configuration/overview/): principles for resource configuration, metadata, and manifest management.
- [Kubernetes — Recommended Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/): `app.kubernetes.io/*` and workload identification.
- [Kubernetes — Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/): `resources`, `namespace`, `images`, `replicas`, patches, and rendering.
- [Kubernetes — Declarative Management of Objects](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/): desired-state model, apply, and change control.
- [Kubernetes — Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/): managing field ownership and conflicts during apply.
- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): namespace scope and cluster-wide resources.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret security and limitations of base64.
- [Argo CD — Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/): managing Applications/Projects and desired state via GitOps.
- [Flux — Kustomization](https://fluxcd.io/flux/components/kustomize/kustomizations/): reconciliation and dependencies between Kustomizations.
