# The Role of GitOps in Deployment Configuration Reconciliation

## 1. What Problem Does GitOps Solve?

Inside a Kubernetes cluster, actual state changes continuously: Pods are recreated, replicas scale up and down, nodes are replaced, endpoints update, and controllers adjust workloads. Deployment configurations can also be altered by multiple actors: CI/CD pipelines, operators running `kubectl` commands, dashboards, operators, or other automated systems.

Without a unified source of truth, it becomes difficult to answer:

- Which application version is authorized to run in production?
- What values should replicas, resource requests, Services, and NetworkPolicies have?
- Where was a change approved and who executed it?
- If cluster configuration drifts from the approved configuration, how should the system respond?
- How do we restore a known deployment state when a release fails?

**GitOps** is an operational model in which the desired state of a system is declared as version-controlled configuration in Git. A controller watches the configuration source, compares desired state with actual cluster state, and performs reconciliation to bring the cluster into alignment with the declared state.

GitOps fits Kubernetes particularly well because Kubernetes itself is built on a declarative model: users describe the target state, and controllers continuously reconcile actual state. GitOps extends that model from individual Kubernetes resources to the entire deployment configuration, approval workflow, and change history.

## 2. Core Principles

A GitOps workflow typically exhibits these characteristics:

1. **Declarative desired state:** manifests, Helm values, or Kustomize overlays describe workloads and configurations to deploy.
2. **Configuration stored in Git:** changes are recorded via commits, branches, tags, and pull requests.
3. **Automated reconciliation:** a controller reads the Git source, renders manifests, and compares them against cluster resources.
4. **Continuous reconciliation:** the controller detects drift and can self-correct according to policy.
5. **Auditable history:** commits and reviews provide a trail of who changed what, when, and why.
6. **Scoped deployment permissions:** an in-cluster controller receives permissions to apply only its assigned resource scope.

Git is the source of truth for approved configuration. The cluster is where that configuration is executed. Runtime states such as Pod IPs, restart counts, or which node hosts a Pod are not hardcoded in Git; those dynamic states are managed by Kubernetes controllers.

## 3. Desired State, Actual State, and Reconciliation

GitOps relies on a reconciliation loop:

- **Desired state:** configuration in Git selected as the target deployment revision.
- **Actual state:** resources currently existing in the Kubernetes API and the state observed by the controller.
- **Diff:** discrepancies between the two states after rendering and normalization.
- **Reconciliation:** actions to create, update, or delete resources so actual state converges toward desired state.

~~~mermaid
flowchart TD
    G[Git repository - approved commit] --> S[Fetch source and render]
    S --> D[Desired manifests]
    D --> C[GitOps controller]
    K[Kubernetes API - actual resources] --> C
    C --> DIFF{Drift detected?}
    DIFF -- No --> OK[Synced / observe]
    DIFF -- Yes --> APPLY[Apply / patch / prune per policy]
    APPLY --> K
    K --> HEALTH[Health assessment]
    HEALTH --> C
    C -->|Repeat on event or interval| D
~~~

The loop is not a one-shot command. The controller continuously watches Git and the Kubernetes API, reacting to events or re-checking on an interval. If a resource is accidentally deleted, the controller can recreate it. If a configuration field is edited manually, the controller can restore the Git value when a self-heal policy is enabled.

### 3.1. Two Controller Layers Working Together

In Kubernetes, at least two reconciliation layers operate:

- **GitOps controller** reconciles Kubernetes resources against manifests rendered from Git.
- **Kubernetes workload controllers** such as Deployment, ReplicaSet, StatefulSet, and Job reconcile Pods, replicas, and workload lifecycles against each resource's spec.

For example, the GitOps controller applies a Deployment with `replicas` set to 3. The Deployment controller then creates a ReplicaSet and maintains three Pods. If a Pod dies, the Deployment controller creates a replacement Pod without the GitOps controller needing to modify the manifest.

GitOps manages cluster/application-level configuration; Kubernetes controllers manage the runtime state of each resource type.

## 4. Pull-Based Delivery and the Role of CI

A common GitOps model is pull-based:

1. CI builds the image, runs tests, scans, and produces an artifact.
2. The artifact is assigned an immutable tag or digest.
3. The pipeline updates manifests/Helm values in Git via a pull request or controlled commit.
4. After the change is approved and merged, the in-cluster controller fetches the new revision.
5. The controller renders configuration and applies it to Kubernetes.
6. The controller monitors sync and health; monitoring confirms application behavior.

~~~mermaid
flowchart LR
    DEV[Developer] --> PR[Source code PR]
    PR --> CI[CI: build / test / scan]
    CI --> IMG[(Container registry)]
    CI --> CFGPR[Config repository PR]
    CFGPR --> REVIEW[Review and approval]
    REVIEW --> MAIN[Protected deployment branch]
    MAIN --> CTRL[In-cluster GitOps controller]
    CTRL --> CLUSTER[Kubernetes cluster]
    CLUSTER --> OBS[Health / SLI / alerts]
~~~

In this model, CI is responsible for building and verifying artifacts; the GitOps controller is responsible for applying approved configurations into the cluster. Pipelines do not need broad write credentials for the Kubernetes API. The controller pulls configurations from Git using separately managed identities and permissions.

Pull-based does not mean webhooks are never used. Webhooks from the Git provider can notify the controller that a repository changed so it fetches sooner. Reading and applying configurations are still performed by the controller from inside the cluster.

### 4.1. Why CI and GitOps Should Not Manage the Same Resource

If CI runs `kubectl apply` directly while a GitOps controller manages the same Deployment, the two systems can continuously overwrite each other. For instance, CI sets image `1.5.0`, while Git still declares `1.4.0`; the next reconciliation reverts the image back to `1.4.0`.

Choose a single authoritative owner for each resource. With GitOps, the pipeline updates Git; the in-cluster controller applies changes. If an out-of-band emergency action occurs, record the change in Git immediately afterward to restore the audit trail and avoid prolonged drift.

## 5. Organizing the Deployment Configuration Repository

A repository should make it clear to reviewers which configurations apply to which applications, environments, and clusters. Multiple layouts exist; one example:

~~~text
platform-config/
├── apps/
│   ├── orders-api/
│   │   ├── base/
│   │   │   ├── deployment.yaml
│   │   │   ├── service.yaml
│   │   │   └── kustomization.yaml
│   │   └── overlays/
│   │       ├── staging/
│   │       │   └── kustomization.yaml
│   │       └── production/
│   │           └── kustomization.yaml
│   └── inventory-api/
│       └── ...
├── clusters/
│   ├── staging/
│   │   └── kustomization.yaml
│   └── production/
│       └── kustomization.yaml
└── platform/
    ├── namespaces/
    ├── network-policies/
    └── observability/
~~~

`base` holds shared configuration; `overlays` contain intentional differences across environments. The `clusters` directory can serve as an entry point telling controllers which resource sets belong to each cluster.

Avoid duplicating entire manifests per environment when only a few values differ. Kustomize overlays, Helm values, or an equivalent renderer reduce duplication. However, overly complex abstractions also make it harder for reviewers to tell what the final manifest looks like.

### 5.1. Example Kustomize Overlay

Base Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api@sha256:1111111111111111111111111111111111111111111111111111111111111111
          ports:
            - containerPort: 8080
~~~

Production overlay:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
replicas:
  - name: orders-api
    count: 5
images:
  - name: registry.example.com/orders-api
    newName: registry.example.com/orders-api
    digest: sha256:2222222222222222222222222222222222222222222222222222222222222222
~~~

The digests in this example are illustrative strings. In practice, use digests provided and verified by the registry/CI. Deploying by digest ensures a revision always points to identical image content; tags can be re-pushed and are therefore less deterministic unless immutability rules are enforced.

## 6. Drift Detection: Catching Divergence from Git

Drift is the difference between running configuration and desired configuration in Git. Common causes include:

- An operator editing replicas or images with `kubectl edit`.
- Another dashboard or pipeline modifying a resource.
- Someone deleting a Service or NetworkPolicy.
- Another controller updating a field that GitOps also manages.
- Defaulting or admission webhooks altering the API object relative to the source manifest.
- A Helm chart or Kustomize rendering differently due to dependency/version changes.

GitOps controllers typically compute a diff between desired manifests and live objects. When drift is detected, the system may report `OutOfSync` or an equivalent status. Detecting drift and automatically correcting drift are two related but distinct functions.

### 6.1. States to Distinguish

| Status | Meaning |
| --- | --- |
| Synced | Live resources match desired configuration per diff rules |
| OutOfSync / Drifted | Differences exist requiring inspection or synchronization |
| Healthy | Resources meet the controller's health criteria |
| Degraded | One or more resources fail health conditions |
| Progressing | Resources are currently rolling out or changing |
| Unknown | Controller cannot determine status, e.g., missing permissions or unreachable API |

An application can be `Synced` yet `Degraded`: manifests were applied properly, but Pods are not Ready due to a bad image or broken dependency. Conversely, an application can be currently `Healthy` yet `OutOfSync` because someone modified live configuration outside Git.

Therefore, never use a single status to declare a release successful. Inspect sync status, health status, and application SLIs together.

## 7. Self-Heal and Prune: Two Behaviors to Configure Deliberately

### 7.1. Self-Heal

Self-heal is the controller's ability to automatically revert live resources back to desired state in Git when drift is detected. For example, Git declares `replicas: 5`; an operator edits the live Deployment to `2`; with self-heal enabled, the controller restores the value to `5`.

Self-heal eliminates unmanaged changes and maintains consistency. However, if an operator is mitigating an incident with an emergency change, self-heal could revert that fix. Emergency change procedures must define how to pause reconciliation, commit changes to Git, and re-enable self-heal once the incident is resolved.

### 7.2. Prune

Prune is the behavior of deleting live resources when they no longer appear in managed desired manifests. For example, a Service is removed from Git; if prune is enabled, the controller deletes that Service from the cluster.

Pruning is useful for cleaning up obsolete resources, yet can have severe consequences if a pull request accidentally deletes an important manifest. For stateful resources, databases, PVCs, or namespaces, enforce protective policies and strict review workflows.

### 7.3. Self-Heal and Prune Are Not Synonymous

| Mechanism | Scenario | Outcome |
| --- | --- | --- |
| Drift detection | Live replicas differ from Git | Marked as OutOfSync/Drifted |
| Self-heal | Live replicas differ from Git and self-correction is enabled | Rewrites replicas to match Git |
| Prune | A resource is no longer in Git and prune is enabled | Deletes the managed live resource |
| No prune | Resource removed from Git while prune is disabled | Live resource may remain, requiring intentional cleanup |

Do not enable pruning broadly without reviewing scope. Use resource-specific policies for namespaces, CRDs, PVCs, or critical resources depending on the controller and operational workflow.

## 8. Example Argo CD Application

Argo CD is a widely used GitOps controller for Kubernetes. An `Application` describes the Git source, config path, revision, and target cluster/namespace.

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-api-production
  namespace: argocd
spec:
  project: production
  source:
    repoURL: https://git.example.com/platform/platform-config.git
    targetRevision: main
    path: apps/orders-api/overlays/production
  destination:
    server: https://kubernetes.default.svc
    namespace: production
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
~~~

This example requires Argo CD and the `Application` CRD to be installed. Repository URL, project, branch, and path must be replaced with actual values. `targetRevision: main` tracks the latest revision of that branch; in production, the branch must be protected by reviews and policies.

With `automated` sync, Argo CD syncs automatically upon detecting a new desired state. `prune: true` allows deleting resources removed from source; `selfHeal: true` corrects live drift. Enable both options intentionally based on risk tolerance.

### 8.1. Monitoring and Operating

~~~bash
# View Application status
argocd app get orders-api-production

# View diff between Git and cluster
argocd app diff orders-api-production

# View deployment history
argocd app history orders-api-production

# Manually sync if policy requires manual sync
argocd app sync orders-api-production

# Inspect managed Kubernetes resource
kubectl get application orders-api-production -n argocd
kubectl describe application orders-api-production -n argocd
~~~

In an auto-sync model, manual sync commands are typically unnecessary for routine commits. The CLI is useful for inspection, diagnostics, or when workflows require manual approval. Avoid using `kubectl apply` directly as a routine delivery path for resources already owned by Argo CD.

## 9. Flux and Alternative GitOps Implementations

Flux is another GitOps controller toolkit. Its architecture typically separates fetching sources from applying configuration:

- **`GitRepository`** or **`OCIRepository`** describes the artifact source.
- **`Kustomization`** describes how to build and apply manifests.
- **`HelmRelease`** describes the desired Helm release.
- Source Controller fetches and stores artifacts; Kustomize/Helm controllers reconcile resources as declared.

Example Kustomization:

~~~yaml
apiVersion: source.toolkit.fluxcd.io/v1
kind: GitRepository
metadata:
  name: platform-config
  namespace: flux-system
spec:
  interval: 1m
  url: https://git.example.com/platform/platform-config.git
  ref:
    branch: main
---
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: orders-api-production
  namespace: flux-system
spec:
  interval: 5m
  path: ./apps/orders-api/overlays/production
  prune: true
  sourceRef:
    kind: GitRepository
    name: platform-config
  targetNamespace: production
~~~

This example assumes Flux controllers and corresponding CRDs are installed. Verify API versions and features against your Flux version. `prune: true` means resources managed by the `Kustomization` may be deleted when removed from source.

Argo CD and Flux differ in Application modeling, source handling, UI, authorization, and controller structure. Both target desired state in Git and continuous reconciliation. Pick one model with clear ownership per resource rather than having two controllers manage the same manifest set.

## 10. CI and GitOps Workflow from Commit to Production

A controlled release workflow:

1. Developer opens a pull request for source code.
2. CI runs unit tests, integration tests, linting, security scans, and builds the image.
3. CI pushes the image to the registry and captures the immutable digest.
4. Pipeline opens a pull request updating the digest or values in the config repository.
5. Reviewers verify the image, manifest diff, policies, and release notes.
6. The pull request is merged into the target environment's branch.
7. The GitOps controller detects the new commit, fetches the source, and renders manifests.
8. The controller computes the diff and syncs resources per policy.
9. Kubernetes controllers create Pods, roll out, and update endpoints.
10. Health checks, synthetic monitoring, and SLIs confirm service operation.
11. If rollout fails, operations reverts the configuration commit or deploys an approved revision.

CI should produce artifact evidence such as SBOMs, scan reports, signatures, and provenance where supply chain policy requires them. A GitOps controller does not replace CI; it ensures the chosen configuration is applied to the cluster.

### 10.1. Cross-Environment Promotion

Do not build separate images for staging and production if you want to guarantee the tested artifact is the released artifact. Promote the same image digest across environments, while per-environment configuration may vary:

| Environment | Artifact | Configuration That May Vary |
| --- | --- | --- |
| Development | Built `sha256` digest | Low replicas, debug logs, sandbox dependencies |
| Staging | Same digest | Near-production resources, test endpoints and policies |
| Production | Same approved digest | Production replicas, resources, autoscaling, secret references, and ingress |

Promotion can be performed via a PR updating the production overlay to the digest that succeeded in staging. This leaves a clear audit trail and enables rollback via `git revert`.

## 11. Secret Management in GitOps

Git is the source of truth for configuration, which does not mean all values belong in plaintext inside the repository. Secrets such as passwords, tokens, private keys, and credentials require dedicated protection.

Common approaches:

- **External Secrets Operator:** manifests in Git reference secrets in an external secret manager; the controller fetches values and creates Kubernetes Secrets.
- **SOPS:** encrypts Secret contents in Git; the controller or deployment workflow decrypts them using securely managed keys.
- **Sealed Secrets:** encrypts Secrets so only the corresponding in-cluster controller can decrypt them.
- **Secret manager/workload identity:** workloads obtain short-lived credentials from an identity system instead of storing static keys.

Never commit plaintext Secrets, kubeconfigs, private keys, or tokens into a repository. Even encrypting secrets in Git does not eliminate the need to protect decryption keys, restrict RBAC, and audit Secret reads.

## 12. RBAC and Governance Boundaries

The GitOps controller needs read access to Git and create/update permissions for Kubernetes resources within its assigned scope. If the controller holds `cluster-admin` across all namespaces, a configuration error or compromised repository could impact the entire cluster.

Safeguards:

- Separate `AppProject` or management scopes by team/namespace when using Argo CD.
- Restrict allowed Git sources, destination clusters/namespaces, and resource kinds.
- Use least-privilege ServiceAccounts and RBAC for controllers.
- Protect Git credentials in a secret store and rotate them periodically.
- Enforce reviews, branch protection, and `CODEOWNERS` for production directories.
- Use admission policies to block non-compliant configs, such as privileged containers or untrusted images.
- Log audits for Git changes, syncs, and administrative actions.

Permission to merge into the production branch is effectively permission to change the cluster. Protect the repository as strictly as direct deployment access.

## 13. Deployment Ordering and Resource Dependencies

A release may include Namespaces, CRDs, operators, Secret references, ServiceAccounts, NetworkPolicies, and workloads. Not all resources can be applied in arbitrary order.

Tools support ordering coordination:

- Argo CD sync waves and hooks.
- Flux Kustomization dependencies.
- Helm chart dependencies and hooks via Helm mechanics.
- Splitting platform components and application components into separate reconciliation units.

For example, CRDs must exist before custom resources are created. Namespaces must exist before workloads inside them. However, sync waves only sequence resource application; they do not solve circular dependencies where two applications wait for each other to become Ready.

Keep dependency graphs simple, separate foundational platform resources from applications, and check actual health conditions. Avoid long-running hooks or arbitrary scripts as substitutes for stateful controllers with clear retries.

## 14. Drift from Kubernetes Self-Modification and Controller-Owned Fields

Not every difference between a manifest and a live object is a manual edit. The Kubernetes API server may apply defaults; admission webhooks may inject sidecars or fields; HPA may modify `spec.replicas`; operators may manage certain fields; mutating controllers may update metadata.

If the GitOps controller compares a field owned by another controller, the system can continuously report drift or overwrite changes back and forth.

For example, HPA adjusts Deployment replicas. If GitOps continually forces `spec.replicas` to a static value, HPA and GitOps fight for control. Identify which fields belong to HPA and which belong to Git, and configure diff/ignore rules or omit the field from manifests per tool recommendations.

Do not use broad `ignore-differences` rules to hide meaningful drift. Every ignored field should have a clear owner and separate observability.

## 15. Rollback and Configuration Recovery

With GitOps, configuration rollback is usually executed by creating a new commit that reverses the change or points configuration to a known revision. Git history reveals the pre-release state and who approved it.

A rollback workflow:

1. Identify the configuration commit that caused the failure.
2. Determine whether the error relates to the image, manifest, Secret reference, policy, or dependency.
3. Confirm the older version is compatible with the current schema and data.
4. Create a revert commit or PR restoring the prior digest/values.
5. Review and merge per emergency procedure.
6. The GitOps controller syncs the new revision.
7. Verify sync status, health status, endpoints, and SLIs.
8. Document the incident and root cause.

A Git rollback does not automatically undo database migrations, emitted messages, written files, or side effects in external services. Migrations should use expand-and-contract with backward-compatibility planning.

### 15.1. When the Git Repository or Controller Fails

| Incident | Impact | Response |
| --- | --- | --- |
| Git provider temporarily unreachable | Controller cannot fetch new revisions; existing workloads generally keep running | Restore connectivity, monitor sync backlog, and verify revision after recovery |
| GitOps controller stopped | Kubernetes keeps running existing resources; drift is not auto-corrected while down | Restore controller, inspect state and diffs before syncing |
| Kubernetes API unreachable | Controller cannot apply or read live state | Restore API/control plane then let reconciliation resume |
| Manifest rendering error | New revision cannot produce valid desired manifests | Fix commit, test rendering in CI, and monitor sync status |
| Git credentials expired | Controller cannot fetch source | Rotate credentials, verify permissions, and check source status |
| Accidental commit deletes resource | May trigger pruning if prune is enabled | Revert commit and restore resource; protect critical resources |

GitOps is not a per-request runtime dependency. When Git or the GitOps controller goes down temporarily, running Pods usually continue serving traffic. However, the cluster loses the ability to receive new configurations and self-correct drift until the GitOps system recovers.

## 16. Protecting Critical Resources from Accidental Pruning

Not every resource should be deleted automatically when a manifest disappears. Identify resources carrying data or broad impact:

- PersistentVolumeClaims and storage resources.
- Namespaces shared across multiple applications.
- CRDs and custom resources holding operational data.
- Databases, queues, and object stores.
- Critical NetworkPolicies, RBAC, and Secrets.

GitOps tools provide protection mechanisms or dedicated annotations for certain resource types. Verify the exact mechanism for the version in use. Additionally, separate foundational and stateful resources from frequently released applications, apply dedicated review policies, and require extra approval before deletions.

Never rely solely on Git history to recover data. Databases and storage require dedicated backups, restore tests, and disaster recovery plans.

## 17. Observing GitOps Operations

Monitor both controller status and the impact of configuration on workloads:

| Category | Signals to Monitor | Meaning |
| --- | --- | --- |
| Source | Fetch errors, authentication failures, artifact revisions | Can the controller fetch new sources? |
| Render | Kustomize/Helm build errors, invalid manifests | Is desired state rendering cleanly? |
| Sync | OutOfSync, sync failures, retry counts, sync duration | Has configuration been applied? |
| Drift | Number of drifted resources, self-heal attempts | Is live state diverging from Git? |
| Health | Degraded, Progressing, unavailable replicas | Are workloads healthy after sync? |
| Security | Unauthorized syncs, repo credential failures, policy violations | Who can alter the cluster and are changes valid? |
| Runtime | Error ratio, latency, saturation, business SLIs | Is the release affecting users? |

A GitOps dashboard should not show only `Synced`. Link Application/Kustomization state with Deployment health, Pod readiness, and application SLIs.

### 17.1. Alerts Should Be Actionable

Example alerts:

- Production Application persistently `OutOfSync` after a merged commit.
- Sync operation repeatedly failing due to render or admission errors.
- Git source authentication failure.
- Application `Degraded` after rollout.
- Drift on RBAC, NetworkPolicy, or critical security resources.
- GitOps controller failing to reconcile for an extended period.

Alerts on `OutOfSync` must account for manual approval policies. An application intentionally waiting for approval can be `OutOfSync` without being an incident. Base alerts on expected workflow state, wait duration, and criticality.

## 18. Runbook: Production Configuration Drifted from Git

When drift is detected:

1. Identify the resource, namespace, and drifting field.
2. View the diff in the GitOps UI/CLI and identify the desired revision.
3. Check audit logs or change records to see who/what tool edited the live object.
4. Determine whether the field is owned by HPA, an operator, an admission webhook, or another controller.
5. If it is an unauthorized change, let self-heal or sync restore it per policy.
6. If it is a valid emergency hotfix, update Git via an emergency PR/commit so desired state reflects the approved change.
7. If the diff would delete critical resources, pause pruning per runbook and verify backups/restores before proceeding.
8. After resolution, confirm `Synced`, healthy status, and unharmed SLIs.
9. Document root cause and add policies to prevent recurrence.

Do not manually delete or edit multiple resources just to make the dashboard green before identifying the source of drift. That can mask root causes and spread unintended changes.

## 19. Onboarding an Application to GitOps

1. **Inventory resources:** Deployment, Service, ConfigMap, Secret references, ServiceAccount, RBAC, NetworkPolicy, HPA, PVCs, and dependencies.
2. **Define owners:** repository, team, namespace, cluster, and managing controller.
3. **Move manifests into Git:** choose Kustomize, Helm, or a unified renderer.
4. **Separate per-environment configs:** base and overlays/values; avoid storing plaintext credentials.
5. **Configure CI:** validate YAML, render manifests, policy checks, image scanning, and diff previews.
6. **Configure GitOps controller:** source, revision, path, destination, and least-privilege access.
7. **Select sync policy:** manual vs. automated; self-heal and prune commensurate with risk.
8. **Protect the repository:** branch protection, required reviews, `CODEOWNERS`, and auditing.
9. **Test drift:** edit a field in a test environment and confirm detection/self-heal works as designed.
10. **Test controlled pruning:** remove a test manifest and verify deletion scope.
11. **Test rollback:** revert a commit and confirm the cluster returns to the prior revision.
12. **Set up monitoring/runbooks:** source health, sync, drift, workload health, and SLIs.

## 20. Common GitOps Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Both CI and GitOps apply the same Deployment | Two systems overwrite configurations | CI updates Git; controller applies to cluster |
| Production Git branch unprotected | Unauthorized parties can alter the cluster | Branch protection, reviews, and `CODEOWNERS` |
| Using overwritable image tags | Same commit may run different image content | Use digests or immutable tags |
| Enabling broad prune without review | Critical resources get deleted | Classify resources, protect stateful ones, review deletions |
| Enabling self-heal without emergency procedures | Hotfixes get reverted by controller | Define incident procedure and update Git immediately |
| Two GitOps controllers manage the same resource | Reconcile conflicts and continuous drift | One owner per resource |
| Overly broad ignore-differences | Important drift goes hidden | Ignore only fields with clear controller owners |
| Storing plaintext Secrets in Git | Exposed credentials and private keys | SOPS, External Secrets, or secret manager |
| Controller holds unrestricted cluster-admin | Compromised repo/controller impacts all tenants | Least-privilege RBAC and project/destination limits |
| Checking only Synced status | Workloads may be Degraded despite applied manifests | Check health and SLIs after sync |
| Never testing prune/rollback | Difficult recovery when releases fail | Practice on test environments |
| Rendering depends on unpinned versions | Manifests vary across builds | Pin charts, plugins, and tool versions |

## 21. Self-Check Questions

1. Where does GitOps define desired state, and who performs reconciliation?
2. How does a GitOps controller differ from a Deployment controller?
3. Why does pull-based delivery reduce cluster write credentials in CI?
4. What is drift? How does drift detection differ from self-heal?
5. What risks can pruning pose to PVCs, CRDs, and databases?
6. Why can an application be `Synced` yet `Degraded`?
7. How should CI build artifacts and update Git so the same image digest moves through staging and production?
8. Why should CI and GitOps not manage the same Kubernetes resource simultaneously?
9. What are the ways to manage Secrets in GitOps without storing plaintext?
10. When HPA controls replicas, how do you prevent conflicts with GitOps?
11. If the Git provider temporarily loses connectivity, how are running workloads and new deployments affected?
12. Does rolling back via `git revert` automatically undo database migrations or side effects?

GitOps consolidates deployment configuration into a single source of truth with history and a review workflow. The controller continuously compares approved configuration against cluster state, detects drift, and syncs according to policy. CI builds artifacts and updates configurations; the GitOps controller applies configurations; Kubernetes controllers maintain runtime workloads; monitoring confirms services meet SLOs. When ownership, RBAC, self-heal, pruning, secret handling, and rollbacks are clearly designed, GitOps enables auditable, repeatable, and consistently recoverable deployments.
