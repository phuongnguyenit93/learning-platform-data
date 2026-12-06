# Self-Managed Argo CD Bootstrap with an Independent Recovery Path

Argo CD can use an Application to manage its own installation manifests and configuration. This brings upgrades, configuration changes, and drift remediation into GitOps. However, if the controller or repo-server itself breaks, you cannot stake the entire recovery plan on asking that Application to sync itself.

In the **DEVOPS_ARGO_CD** module, Git is the source of desired state and Argo CD reconciles with Kubernetes. For a self-managed system, an independent operational path is also required: an authorized operator uses the Kubernetes API, verified artifacts, and protected credentials to restore the control layer before handing reconciliation back to GitOps.

This lesson designs bootstrapping, ownership transfer, upgrades, and recovery drills on a lab cluster. Placeholder repo names, contexts, and versions in the examples must be replaced with real environment details. Do not run destructive namespace or CRD drills on a cluster managing production workloads.

## 1. Self-Management Does Not Eliminate the Need for Bootstrapping

There are two distinct phases:

1. **Bootstrap:** external tooling installs CRDs, RBAC, Argo CD workloads, and initial access configuration.
2. **Self-management:** a running Application reads Git and reconciles Argo CD manifests from the chosen source.

```mermaid
flowchart TD
    O[Operator or bootstrap tool] --> K[Management Kubernetes API]
    K --> A[Running Argo CD]
    A --> G[Git: reviewed Argo CD config]
    G --> A
    R[Known-good artifacts and independent recovery credentials] --> O
```

The self-management loop only works once components capable of reading Git and calling the API are already running. Repo credentials cannot be created for the first time by an Application that cannot yet read the private repo holding those very credentials, unless another bootstrap mechanism breaks the dependency cycle.

Nor does self-management automatically recover from every failure mode. A Deployment can be recreated by Kubernetes when a Pod dies, but a broken repo-server config, missing RBAC, or a version that fails to start can halt the reconciliation loop. The recovery path must be prepared while the system is healthy.

The [Manage Argo CD Using Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#manage-argo-cd-using-argo-cd) documentation describes the pattern using Kustomize with upstream manifests and configuration overlays. This lesson adds an independent operational design around that pattern.

## 2. Defining What an Independent Recovery Path Means

An independent recovery path does not require the failing Argo CD UI/API, repo-server, or Application to work first. It still has dependencies, but those dependencies must be explicitly identified and tested.

| Dependency | What is needed when Argo CD is broken |
|---|---|
| Management cluster Kubernetes API | Network path and identity granted bootstrap/recovery permissions |
| Known-good version manifests | Rendered output or bundle available outside the failing Argo CD render path |
| Container images | Registry/mirror reachable per the recovery plan |
| Repo/cluster/SSO credentials | Re-provisioning source or protected backup, plus required decryption keys |
| Tooling | `kubectl`, version-matched Argo CD CLI, and rendering tools if needed |
| Operator | Runbook, delegated scope, and emergency privilege escalation method |

If the backup lives inside the very namespace that gets lost, or decryption keys can only be read through a service not yet restored, that path is not independent enough. If all artifacts can only be fetched from a Git server currently experiencing an outage, another verified copy/mirror is required.

If the management cluster's Kubernetes API itself is down, the infrastructure/control plane layer must be restored via platform mechanisms first. `kubectl apply` cannot fix an unreachable API server. Argo CD recovery and full cluster recovery are two scopes that must be kept distinct.

Kubernetes access must also be tested when normal SSO is unavailable, if that is a chosen scenario. Do not wait until an outage to discover every operational identity depends on a broken identity provider.

## 3. Preparing Three Recovery Artifact Groups

Do not use a single file for every purpose:

| Group | Contents | What must not be assumed |
|---|---|---|
| Known-good runtime | CRDs, RBAC, Deployments/StatefulSets, Services, and rendered runtime config | Does not automatically contain full repo/cluster credentials or Argo CD state |
| Argo CD data backup | Applications, AppProjects, ApplicationSets, and configs/secrets within actual export scope | Does not replace workload data backups on target clusters |
| Dependency record | Versions, digests/checksums, replicas, identities, DNS/registry/secret providers, and recovery order | Useless if untested for retrieval during an incident |

You should have the recovery runtime in two verified forms: normal configuration and a configuration **pausing reconciliation controllers**. The paused variant sets application-controller and ApplicationSet controller to 0 replicas matching real topology while keeping other needed components running. It lets you inspect/import configuration before restored Applications start auto-syncing.

The names `runtime-good.yaml` and `runtime-paused.yaml` in this lesson are artifact conventions only. The paused variant must be prepared and reviewed from the known-good variant; it is not an upstream manifest available for download under that name. Do not stop repo-server or argocd-server if that stage's goal is testing rendering/API and restoring access.

Each artifact bundle should be tied to a control Git commit, Argo CD version, rendering tool, and verification timestamp. Store them where responders can access them outside Argo CD. If secrets are included, apply corresponding protection and read access controls.

## 4. Repository Structure and Version-Pinned Installation

Platform repo example:

```text
platform-gitops/
├── bootstrap/
│   ├── argocd-self-project.yaml
│   └── argocd-self-application.yaml
├── platform/
│   └── argocd/
│       ├── kustomization.yaml
│       ├── vendor/
│       │   └── install.yaml
│       └── patches/
│           └── argocd-cm.yaml
└── recovery/
    ├── runtime-good.yaml
    ├── runtime-paused.yaml
    └── runbook.md
```

The `recovery` directory represents the published artifact bundle; do not force storing all sensitive files in Git. Backups containing secrets belong in a separately protected backup store. Rendered runtime manifests without real credentials also need verification before publishing.

`vendor/install.yaml` is the official manifest of **a selected and verified tag/revision**. When preparing it, fetch from the official source for your distribution, verify checksum/origin, and record the version. Do not let recovery manifests depend on a `stable` URL whose contents can change later.

`platform/argocd/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: argocd
resources:
  - vendor/install.yaml
patches:
  - path: patches/argocd-cm.yaml
```

`platform/argocd/patches/argocd-cm.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
data:
  url: https://argocd.example.com
```

This URL does not automatically create an Ingress, DNS record, or certificate. Configure the real URL only when the corresponding access components are ready. SSO/RBAC/HA/registry customizations should live in reviewed overlays and in the appropriate recovery bundle.

This lesson does not pin an arbitrary version number as "latest." Choose a supported release per environment policy, read upgrade notes, and use the exact verified version for the corresponding bootstrap/recovery run. With HA, workload names, replicas, and Redis dependencies may differ from a simple installation example.

## 5. Self-Managing Project and Application Are Administrative Config

`bootstrap/argocd-self-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: platform-self
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  description: Quan ly runtime Argo CD trong cluster quan ly
  sourceRepos:
    - https://git.example.com/platform/platform-gitops.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: argocd
  clusterResourceWhitelist:
    - group: apiextensions.k8s.io
      kind: CustomResourceDefinition
    - group: rbac.authorization.k8s.io
      kind: ClusterRole
    - group: rbac.authorization.k8s.io
      kind: ClusterRoleBinding
  namespaceResourceWhitelist:
    - group: '*'
      kind: '*'
```

These cluster-scoped kinds reflect a typical Argo CD installation; you must still check the output of your selected release. If other kinds appear, evaluate the need before opening the whitelist. The `argocd` namespace is bootstrapped outside this Application; do not hand namespace deletion lifecycle to the self Application by default.

Being able to edit RBAC, CRDs, and resources in the Argo CD namespace is an administrative privilege. A whitelist does not turn such a config source into a repo where all app teams commit together. Restrict who can edit, review, and sync this project to platform administration scope.

`bootstrap/argocd-self-application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: argocd-self
  namespace: argocd
spec:
  project: platform-self
  source:
    repoURL: https://git.example.com/platform/platform-gitops.git
    targetRevision: '<CONTROL_COMMIT_SHA_DA_KIEM_CHUNG>'
    path: platform/argocd
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
```

Replace the placeholder with a real commit containing the verified runtime. The self Application and project sit outside `platform/argocd`, so the example avoids having the Application render its own definition in the same loop. The bootstrap source managing these two objects is defined separately.

The baseline has no automated sync, prune, or resource deletion finalizer on the self Application. This is an initial operational choice to observe ownership transfer and decide lifecycle; it does not guarantee every cascading delete is harmless. A default CLI delete command can still choose cascade.

Current documentation requires `ServerSideApply=true` when Argo CD self-manages. Check requirements per release, especially given the size of the ApplicationSet CRD and apply method changes. See [Server-Side Apply Requirement](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#server-side-apply-requirement).

## 6. Initial Bootstrap via the Kubernetes API

Perform on a clean lab cluster or an environment with an ownership transfer plan. From the verified repo:

```bash
kubectl --context management config current-context
kubectl --context management create namespace argocd
kubectl kustomize platform/argocd
kubectl --context management apply --server-side \
  -k platform/argocd
```

If the namespace already exists, verify the cluster and purpose, then skip creation. Inspect the rendered output before applying; the installation includes cluster-scoped CRDs and RBAC, so the namespace flag does not confine all effects to one namespace.

When migrating from client-side apply/Helm or upgrading across milestones with special instructions, read the field ownership plan first. Some upgrade paths require `--force-conflicts`; that flag transfers field ownership and can overwrite out-of-source customizations, so do not add it as a blanket fix for all conflicts.

Wait for CRDs and workloads of the chosen topology. Common names in a simple installation:

```bash
kubectl --context management wait --for=condition=Established \
  crd/applications.argoproj.io --timeout=120s
kubectl --context management wait --for=condition=Established \
  crd/appprojects.argoproj.io --timeout=120s
kubectl --context management -n argocd get deployments,statefulsets,pods
kubectl --context management -n argocd rollout status \
  deployment/argocd-repo-server --timeout=180s
kubectl --context management -n argocd rollout status \
  statefulset/argocd-application-controller --timeout=180s
```

Add checks for `argocd-server`, ApplicationSet controller, Redis, and auth components per your installation. Do not assume every system has the exact same workload kinds/names as the example.

After the runtime is running, provision repo credentials via your chosen secret source. Do not place real credentials into `argocd-self-application.yaml`. If using a secret controller to supply repo credentials, ensure that controller has its own independent bootstrap/recovery path early enough for the self Application to read the repo.

Finally, create the project and self Application via the Kubernetes API:

```bash
kubectl --context management apply -f bootstrap/argocd-self-project.yaml
kubectl --context management apply -f bootstrap/argocd-self-application.yaml
```

This stage does not require Argo CD to install itself from an uninitialized state. The bootstrapper has created the conditions for the GitOps loop to begin in a controlled manner.

## 7. Transition to Self-Management and Verify Ownership

Log in to Argo CD per lab procedure and inspect the diff before the first self-managed sync:

```bash
argocd app get argocd-self
argocd app diff argocd-self
argocd app sync argocd-self
argocd app wait argocd-self --sync --health --timeout 300
```

The first diff must be explained: are there unintended changes to images, RBAC, replicas, Service selectors, or auth settings? A successful bootstrap apply does not mean every field has been cleanly adopted by the self Application.

Do not leave a Helm release, periodic `kubectl` pipeline, and the self Application all continuously managing the same runtime from different sources. Choose the owning source after transfer and stop competing writers, while retaining external recovery permissions for authorized scenarios.

Once baseline and recovery have been drilled, controlled auto-sync can be considered. Illustrative fragment:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
    syncOptions:
      - ServerSideApply=true
```

Update the fragment in the self Application's bootstrap source and deploy per workflow. With a pinned commit SHA, auto-sync will not automatically pick up new repo commits; promotions still require updating the desired SHA. `prune: false` does not forbid an authorized user from invoking prune or cascading delete through another path.

Self-healing drift can fight an emergency patch if the self Application keeps running with the old desired state. Therefore, the runbook needs a step to control the source that overwrites configuration before responders intervene directly.

## 8. Upgrades as Control-Plane Changes

Upgrading a self-managed Argo CD can alter the controller, repo-server, RBAC, CRDs, rendering tools, and status assessment logic. Reviewing an image tag alone is not enough to understand the full change.

Before upgrading, have the running version recorded, known-good artifacts, restorable backups, and the corresponding runbook. Update vendor/overlay manifests in a change whose rendered output can be inspected. Do not simultaneously change versions, transfer ownership from Helm, change registries, and overhaul SSO settings without strong justification and thorough testing.

| Checkpoint | Required evidence |
|---|---|
| Release/upgrade notes | Steps between current and target version have been read |
| Rendered manifests | Changes to images, RBAC, CRDs, replicas, and configs are explained |
| Server-side apply | Field ownership strategy matches the upgrade path |
| Repo/cluster connectivity | Auth config still works on the new runtime |
| App/Project/ApplicationSet | Used CRDs and features are still parsed properly |
| Recovery | Artifacts and credentials exist to roll back or fix forward per tested plan |

For instance, upgrade docs from 3.2 to 3.3 note that the ApplicationSet CRD exceeds client-side apply annotation limits and requires proper SSA handling. That is an illustrative milestone showing why upgrade guides must be read, not a recommendation to choose 3.3 as current. See [v3.2 to 3.3](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/3.2-3.3/).

Keep outputs and versions of the last known-good state before upgrading. Do not treat "switching the image back to the old tag" as a complete rollback: CRDs, new fields, configurations, and persisted state may not be backward-compatible. When recovering, use the drilled artifact bundle and version plan rather than blindly downgrading.

## 9. Backing Up Argo CD Config and Data with the Right Scope

Argo CD provides `argocd admin export` and `argocd admin import` to back up/restore management data. Admin commands use appropriate Kubernetes access; the runbook does not need to rely on a healthy UI session to read data from the cluster.

Example exporting to a file with verified CLI output flags:

```bash
argocd admin export --help
argocd admin export --context management -n argocd --out backup.yaml
```

`backup.yaml` can contain secrets and credentials. Store it in a protected location, apply your backup system's encryption/access controls, and do not commit it to public repos. Do not print the entire file into job logs or drill reports.

You must specify the exact context and namespace. Documentation notes that exporting the wrong namespace may not fail with an error; thus, a file existing and the command exiting 0 does not prove the backup is complete. Cross-check expected resource counts/types through a process that does not expose secret values.

If using Applications/ApplicationSets across multiple namespaces, check configuration and export scope flags for your exact CLI version. Do not assume only the `argocd` namespace holds objects. During import, also choose matching namespace scopes to avoid silently missing Applications on restore.

Current docs also describe `--strip-status` for exporting clean manifests without status. This flag depends on version; use it only after checking help and backup intent. Historical status does not prove workload state after restore. Stripping status also does not make a secret-containing file safe to publish.

See [Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/) and [admin export](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_export/). Record CLI/runtime versions and run import drills with matching versions rather than accumulating exports that have never been read back.

Argo CD backups do not replace backups of application databases/PVCs, cloud IAM, DNS, registries, or the management cluster. External dependencies outside the export belong in a separate recovery bundle.

## 10. During an Incident: Control Writers Before Fixing

The first step is isolating the failure layer: Kubernetes API, Argo CD runtime, UI/SSO access, Git rendering, or target cluster authentication. Do not delete the namespace to "reinstall quickly" before knowing what must be preserved.

If the Kubernetes API is still up, use the independent recovery identity to read state:

```bash
kubectl --context management -n argocd get deployments,statefulsets,pods
kubectl --context management -n argocd get applications,appprojects,applicationsets
kubectl --context management -n argocd get events --sort-by=.lastTimestamp
```

Do not dump full Secrets. Read logs from the needed components and protect potentially sensitive data in logs.

Before direct-applying known-good artifacts, control the self Application and sources that might overwrite config. When the object still exists and the installation supports the field, automated sync can be temporarily disabled via the Kubernetes API:

```bash
kubectl --context management -n argocd patch application argocd-self \
  --type merge -p '{"spec":{"syncPolicy":{"automated":{"enabled":false}}}}'
```

This patch does not cancel an in-flight operation and does not prevent another system from overwriting the Application. Check bootstrap sources, parent Applications, ApplicationSets, or related pipelines. Do not delete the self Application as a way to pause, because deletion paths can affect runtime resources.

For incidents requiring wide recovery, you can hold application-controller and ApplicationSet controller at 0 replicas per runbook to halt automated reconciliation loops. This affects Applications managed by the instance, so it must fall within an approved incident scope. Record replicas and topology prior to changes if still readable.

```bash
kubectl --context management -n argocd scale \
  statefulset/argocd-application-controller --replicas=0
kubectl --context management -n argocd scale \
  deployment/argocd-applicationset-controller --replicas=0
```

These names/kinds follow the illustrative topology, not a universal template for every installation. Block or coordinate external actors that can still trigger new operations. Kubernetes workloads and operators on target clusters do not stop merely because Argo CD controllers are scaled down.

## 11. Restoring the Runtime Without Re-Enabling Bulk Reconciliation

The runbook should start with the prepared paused artifact. It restores the runtime at the exact version while keeping reconciliation controllers inactive.

You can generate the paused variant with a recovery overlay that changes only replicas. For example, add `recovery/paused/kustomization.yaml` to the bundle prepared while healthy:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../platform/argocd
replicas:
  - name: argocd-application-controller
    count: 0
  - name: argocd-applicationset-controller
    count: 0
```

Verify the overlay targets the right workload kinds/names and does not drop other customizations. Publish both rendered files from the same verified baseline:

```bash
kubectl kustomize platform/argocd > recovery/runtime-good.yaml
kubectl kustomize recovery/paused > recovery/runtime-paused.yaml
```

This is an artifact preparation step, not generating files in an emergency from an unverified checkout. Runtime manifests do not contain real credentials if the environment places credentials in a separate protected source. Inspect rendered Secret/ConfigMap contents before deciding storage location.

During recovery, verify context/namespace, check the artifact, and apply via the Kubernetes API:

```bash
kubectl --context management apply --server-side \
  -f recovery/runtime-paused.yaml
kubectl --context management -n argocd get deployments,statefulsets,pods
```

If ownership conflicts occur, read the version guide and verify which fields to take over before using approved force-conflicts options. Do not delete CRDs to resolve apply errors; deleting CRDs can wipe custom resources holding management configuration.

For a lost namespace, recreate the namespace and install CRDs/runtime from the verified bundle before importing data requiring CRDs. When the namespace still exists, inspect existing config/secret fields to avoid accidentally restoring stale data over credentials rotated during the incident.

Verify `argocd-server`, `repo-server`, Redis/auth, and dependencies required for verification. Controllers staying paused is the expected state in this step; do not treat 0 replicas as an error and immediately start everything up.

## 12. Restoring Config, Secrets, and Re-Enabling Step by Step

A healthy runtime is only the foundation. Restore repository/cluster credentials, TLS/known-hosts, SSO/RBAC config, projects, and Applications per inventory. If using an external secret provider, restore its auth path and controller/provider early enough; do not rely on it being installed solely by an Application that cannot read its repo yet.

You can preview the import plan on CLI versions that support it:

```bash
argocd admin import backup.yaml --context management -n argocd \
  --application-namespaces argocd \
  --applicationset-namespaces argocd \
  --dry-run
```

The example above is only for lab objects in the `argocd` namespace. Adjust scopes to match your actual backup and setup; check `--help` for your exact version first. After verifying contents and impact, import without dry-run:

```bash
argocd admin import backup.yaml --context management -n argocd \
  --application-namespaces argocd \
  --applicationset-namespaces argocd
```

Do not add `--prune` or conflict overrides to the default recovery command. `--prune` can delete secrets/Applications/projects missing from the backup; an older or narrowly scoped backup should not decide to delete current state. See [admin import](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_import/).

Keep controllers paused while inspecting restored Applications. Backups may contain auto-sync, prune, older source revisions, and historical operations/statuses. Keep automation held on unapproved Applications, and check ApplicationSet templates and parent sources so they do not overwrite unintended policies.

If credentials are suspected compromised, prioritize issuing/restoring valid credentials per incident procedure rather than re-importing old credentials verbatim. For secrets holding auth/token-signing keys, understand session impacts and revoke per your auth system. Do not equate a decryptable backup with every identity inside it still being trustworthy.

Before re-enabling reconciliation, ensure these conditions hold:

- Source/revision/path of the self Application point to the intended baseline.
- Repos render cleanly with the restored runtime tooling.
- Cluster registrations and destinations are verified against the right environments.
- Unapproved Applications will not auto-sync/prune when controllers return.
- No ApplicationSet/pipeline is concurrently creating or altering objects unexpectedly.

Then start `application-controller` at its recorded replica count, test a small set of Applications with diff/manual sync, and only then restore the ApplicationSet controller and automated policies scope by scope. Do not use `replicas=1` as a universal restore value for HA or sharded topologies.

If only UI/Ingress is broken while the runtime is healthy, Kubernetes port-forward can be used per procedure to reach `argocd-server`. It does not bypass auth or fix a broken SSO config; emergency operational identities and privilege-granting mechanisms must still be prepared separately.

## 13. Drilling a Repo-Server Failure in a Lab Cluster

A drill must measure the independent path, not just prove a healthy Argo CD can sync itself again. Use a separate lab cluster with no production Applications, a manual-sync baseline, and prepared artifacts/credentials.

Before testing, record image/digest, replicas, self Application revision, and a normal render/sync result. Retrieve artifacts via a path outside Argo CD. Do not delete namespaces or CRDs to manufacture a failure.

A small fault could be switching the repo-server image to a non-existent address. Run only after confirming the container name and choosing this fault for the lab:

```bash
kubectl --context management -n argocd get deployment argocd-repo-server \
  -o jsonpath='{.spec.template.spec.containers[*].name}'
kubectl --context management -n argocd set image \
  deployment/argocd-repo-server \
  argocd-repo-server=registry.invalid/argocd:recovery-lab
```

The `.invalid` address is intentionally unusable as a live registry. Depending on rolling updates and replicas, old Pods may continue serving partially; do not conclude rendering has failed merely because `set image` succeeded. Inspect rollout, Pods/events, and attempt a lab-scoped render request to observe real impact.

After confirming the failure scenario, execute the independent runbook: freeze automation/writers, pause needed controllers, apply known-good `runtime-paused` via the Kubernetes API, and restore needed config. Do not rely on the self Application's Sync button to fix a repo-server unable to provide the desired render path.

```bash
kubectl --context management -n argocd rollout status \
  deployment/argocd-repo-server --timeout=180s
kubectl --context management -n argocd get pods
```

Once repo-server and dependencies are healthy, verify the desired baseline and resume controllers at recorded replica counts. For a single-replica lab with confirmed topology, restore each controller to one replica; for other topologies, use the recorded counts.

Check the self Application diff before syncing. Ensure the live image returned to baseline and repo rendering works. Then execute a low-impact lab ConfigMap change through review/revision/sync to prove the system does not merely have Running Pods, but can actually deploy.

Measure time from fault detection to reachable runtime and to a successful verification sync. These two milestones can differ. Document evidence showing which steps still depended unexpectedly on Git, registries, secret providers, or approvers.

A follow-up drill can test broken SSO or lost repo credentials, but keep scenarios separate to isolate root causes and remedies clearly. Do not inject multiple simultaneous faults before each individual recovery path is understood.

## 14. Operational Criteria and Common Pitfalls That Break Recovery

| Issue | Consequence | Design verification |
|---|---|---|
| Storing only Git config without recovery credentials/keys | YAML is readable, but repos/clusters/secrets cannot be accessed | Test fetching credentials via the planned path during drills |
| Artifacts pulled from a mutable ref | Recovery bundle no longer matches what ran cleanly | Pin versions, commits, and checksums; store verified bundles |
| Backup taken in wrong namespace or narrow scope | Import succeeds yet misses apps/configs | Cross-check inventory and run restore drills |
| Starting controllers immediately after import | Can auto-sync/prune unreviewed stale desired state | Use paused artifacts and inspect policies before resuming |
| Self-heal or parent source still overwriting faulty config | Emergency patches get reverted | Control all owning sources before direct intervention |
| Treating image rollback as sufficient | CRDs/configs/field ownership remain incompatible | Restore using tested version bundles and upgrade guides |
| Single SSO account for every path | Loss of access when IdP or SSO config breaks | Maintain explicitly delegated independent recovery access |
| Deleting namespace/CRD to reinstall | Can lose critical configuration and credentials | Prefer controlled patching/apply; triage incident first |
| Untested backup imports | Unknown compatibility or missing data | Rehearse restore plus a verification sync |

Set recovery time objectives and acceptable config-loss tolerances per organizational needs. For example, "restore control layer within 30 minutes, management data backup at most 24 hours old" are illustrative targets only; they must be measured through drills, not inferred from having daily backup files.

Docs/runbooks must clearly specify authorized responders, artifact locations, backup decryption, topology/replicas, credential sources, pre-resume checks, and how emergency edits are reconciled back to Git. If direct-apply fixed the runtime, update or re-select the proper desired source before handing control back to self-heal.

A self-managed bootstrap meets requirements when initial setup is reproducible, ownership does not overlap, Git changes deploy accurately, backups restore cleanly, and the independent repair path works while Argo CD itself is broken. Then self-management provides consistent operations while retaining recovery from outside its own reconciliation loop.