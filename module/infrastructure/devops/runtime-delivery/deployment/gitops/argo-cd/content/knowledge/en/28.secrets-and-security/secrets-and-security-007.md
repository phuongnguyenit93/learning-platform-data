# Reducing Permissions on repo-server, Plugin Sidecars, and the Application Controller

`repo-server` processes repository contents, plugins execute rendering tools, and the application controller reconciles and writes resources to target clusters. If any component holds credentials or permissions beyond its role, a plugin bug, modified source, or compromised account can expand blast radius beyond the original application.

In the **DEVOPS_ARGO_CD** module, Git is the source of desired state and Argo CD reconciles against Kubernetes. Least privilege requires keeping source reads, rendering, comparison, sync, and health working properly while bounding what each component can read or write. This lesson builds a permission map, sample configurations, and a verification lab for a concrete application scope.

Context names, namespaces, images, and URLs are illustrative. Check your Argo CD release, installed chart/operator, and effective manifests before applying. Hands-on commands target a prepared lab only; do not delete `ClusterRoleBinding`s or disable controller tokens in production from a generic template.

## 1. Least privilege spans multiple layers

```mermaid
flowchart LR
    G[Permitted Git and read credential] --> R[Repo-server]
    R --> P[CMP sidecar: render]
    R --> C[Application controller]
    P --> R
    C --> M[Management cluster Kubernetes API]
    C --> D[Target cluster Kubernetes API]
    I[Target credential or workload identity] --> C
```

Do not collapse all layers into a single Kubernetes `Role`:

| Layer | What to restrict |
|---|---|
| Kubernetes RBAC | Principal, cluster, namespace, API group, resource, and verb |
| Git/Helm/OCI credentials | Specific repositories, read/write, and credential source |
| Secret store/cloud identity | Which paths/keys can be read or tokens obtained |
| Filesystem/volumes | Files, sockets, credentials, tmp, and write permissions |
| Network | Required Git, registry, cache, API, provider destinations, and ports |
| Container runtime | UID, capabilities, filesystem, privilege flags, and resource limits |
| Argo CD policy | Repos/destinations/resources accepted by `AppProject` |

A container without a Kubernetes token can still read private repos via passed or mounted credentials, or use a cloud identity injected by admission. Conversely, removing Git write rights does not remove the controller's ability to apply to Kubernetes if target credentials remain broad.

Define scope based on active duties and actual data paths. A `ServiceAccount` name or "read-only" label does not by itself prove there are no write privileges elsewhere.

## 2. Map existing identities and permissions before editing

Distinguish the Argo CD management cluster from workload clusters. The `management` context in the commands below refers to the lab management cluster. Default Deployment/StatefulSet names may differ when installed via chart or operator.

```bash
kubectl --context management -n argocd get deployment argocd-repo-server \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{"\t"}{.spec.template.spec.automountServiceAccountToken}{"\n"}{.spec.template.spec.containers[*].name}{"\n"}{.spec.template.spec.containers[*].image}{"\n"}'
kubectl --context management -n argocd get statefulset argocd-application-controller \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{"\n"}{.spec.template.spec.containers[*].image}{"\n"}'
```

Cross-check against live Pods to spot changes from admission or operators. An unset `automountServiceAccountToken` field must be resolved together with the `ServiceAccount` and cluster defaults/admission, not assumed false.

Minimum inventory per container:

- `ServiceAccount`, RBAC bindings, and cloud/workload identity rights.
- Secret references, `envFrom`, projected tokens, and mounted credential files.
- `volumeMounts`, shared sockets, `hostPath`, tmp, and cache directories.
- Images/versions, entrypoints, init containers, and tools executed during render.
- Network endpoints needed, plus `exec`/`port-forward`/debug admin paths.
- Cluster credentials used by the controller when talking to each destination.

Do not dump all Secrets, environments, or kubeconfigs to build an inventory table. Use reference names and needed policies/permissions; read actual values only when authorized for a specific goal.

RBAC is additive across bindings. Adding a narrow `Role` does not revoke permissions from an existing broad `ClusterRoleBinding`. Every permission planned for removal must be traced to its source binding and verified after changes, including bindings targeting ServiceAccount groups.

## 3. `repo-server`: serving renders without cluster write privileges

Standard `repo-server` accesses sources and generates manifests; it should not be granted workload-apply rights just to render. Upstream stable `repo-server` manifests currently set `automountServiceAccountToken: false`. Inspect your installation rather than adding broad bindings when a plugin errors. See [Upstream repo-server Deployment](https://github.com/argoproj/argo-cd/blob/stable/manifests/base/repo-server/argocd-repo-server-deployment.yaml).

Disabling auto-mounted tokens removes one default credential path; it does not revoke explicitly mounted credentials or cloud identities. Separately inspect `env`, volumes, projected tokens, and admission-injected config.

Git permissions should match source fetching; `repo-server` normally needs no push/merge credentials. Do not use an organization admin token simply because it can access every dependency. Grant access to needed repositories/scopes and verify TLS/SSH host identities per environment.

Restricting sources with `AppProject`/repository policies helps, yet Helm dependencies or Kustomize remote bases can lead tools to additional sources. Tool network access and credentials must reflect that, not just the root `repoURL` list. See [Argo CD Git and Helm repository security](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#git--helm-repositories).

If a plugin demands `kubectl apply` or reading all Secrets to generate manifests, revisit the plugin contract. Rendering should usually produce desired objects; applying belongs to the policy-governed sync flow. Exceptional needs require separate principals, scopes, and evidence rather than inheriting full controller privileges.

`repo-server` still processes sources from trusted repos. Permissions to edit/merge sources can affect render tools or deployment output; `securityContext` does not replace source review, image/plugin provenance, and destination restrictions.

## 4. CMP: choosing tools, parameters, and credentials per task

A plugin runs rendering tools inside a sidecar. Plugin config is baked into the image or mounted at the path CMP expects; do not treat `ConfigManagementPlugin` in examples as a new Kubernetes CR to apply directly.

Example `plugin.yaml` for a plugin running only Kustomize already inside the image:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ConfigManagementPlugin
metadata:
  name: kustomize-restricted
spec:
  version: v1
  discover:
    fileName: kustomization.yaml
  generate:
    command:
      - kustomize
      - build
      - .
  preserveFileMode: false
  provideGitCreds: false
```

Fixed commands prevent turning an Application parameter into an arbitrary shell command. Plugins using shells still need proper quoting/input validation per contract; the `ARGOCD_ENV_` prefix does not make an `eval`-ed string safe.

`provideGitCreds: false` keeps the plugin from requesting that Git credential-sharing mechanism. Enabling `true` when genuinely needed grants runtime repo credential access, so the plugin and sources must be trusted for that scope. `preserveFileMode: false` drops original executable bits, yet does not prevent a tool from explicitly invoking `sh script.sh`. See [CMP additional settings](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/#additional-settings).

Install only needed tools inside a controlled image, pin versions/digests, and verify artifacts per policy. Downloading arbitrary scripts/binaries from the Internet on every `generate` both introduces dependencies and requires hard-to-control network access.

If a plugin only renders data without needing a secret provider, do not mount decryption keys or provider tokens into the sidecar. If secret injection is needed, scope provider identity/paths/TTL and inventory plaintext outputs/caches; moving secret delivery to the destination can remove those privileges from rendering entirely.

Stdout must be valid manifests, errors must return nonzero, and stderr must contain only needed diagnostics. Do not log `env` or credentials to prove the plugin received access; that can create a new secret copy.

## 5. Sidecars do not create a separate ServiceAccount or network

Containers in the same Pod share one `serviceAccountName`; you cannot select a different ServiceAccount per container via that field. Auto-mounted tokens/`volumeMounts` can be controlled per container config, yet a sidecar does not get a separate Kubernetes RBAC domain just from having a different container name.

Containers also share the Pod network namespace. Standard `NetworkPolicy` selects Pods; it cannot set different allow/deny rules for `repo-server` and a plugin by container name. If `repo-server` must reach Git while a plugin in the same Pod must not be trusted with that path, design stronger isolation rather than expecting container-named policies to separate them.

Filesystems can be separated via `volumeMounts`. Mount only volumes needed for the CMP protocol, plugin config, and working directory. Do not mount kubeconfigs, cluster credentials, repository secrets, or another component's entire home directory for convenience.

CMP docs require a separate `/tmp` volume from `repo-server` to reduce path traversal risks. Do not combine both containers' `/tmp` into one shared `emptyDir` just for easier debugging. See [Register the plugin sidecar](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/#register-the-plugin-sidecar).

Shared sockets are privileged interfaces, not harmless plain files. If enabling Git ASKPASS sharing, inspect the dedicated socket/volume per docs and what permissions the plugin receives; do not share more directories than the protocol requires.

Keep `shareProcessNamespace` off unless a defined need exists. If teams/sources/plugins do not share the same trust domain, consider separate instances or render environments. Sidecars in the same Pod with minimal volumes reduce exposure, yet do not equal the isolation boundary of a separate cluster or instance.

## 6. Hardening template for the `repo-server`/CMP Pod must merge with the release-matched base

The snippet below is an intentional patch for the lab Deployment, not a complete Argo CD install. Keep other required containers/initContainers/envs/volumes from your release-matched base. The plugin image must include needed shells/tools, support UID 999, and run the CMP entrypoint shared from the install.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: argocd-repo-server
  namespace: argocd
spec:
  template:
    spec:
      automountServiceAccountToken: false
      shareProcessNamespace: false
      securityContext:
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: argocd-repo-server
          securityContext:
            runAsNonRoot: true
            runAsUser: 999
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
        - name: kustomize-restricted
          image: registry.example.com/platform/cmp-kustomize@sha256:<REAL_64_HEX_DIGEST>
          command:
            - /var/run/argocd/argocd-cmp-server
          securityContext:
            runAsNonRoot: true
            runAsUser: 999
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: var-files
              mountPath: /var/run/argocd
              readOnly: true
            - name: plugins
              mountPath: /home/argocd/cmp-server/plugins
            - name: restricted-plugin-config
              mountPath: /home/argocd/cmp-server/config/plugin.yaml
              subPath: plugin.yaml
              readOnly: true
            - name: restricted-cmp-tmp
              mountPath: /tmp
      volumes:
        - name: restricted-plugin-config
          configMap:
            name: restricted-plugin-config
        - name: restricted-cmp-tmp
          emptyDir:
            sizeLimit: 256Mi
```

Substitute the digest and confirm `var-files`/`plugins`/init volumes are properly present in the base. ConfigMap `restricted-plugin-config` must hold key `plugin.yaml` from section 4. Do not apply this patch in a way that unintentionally overwrites existing container/volume lists; render the full resulting config and review diffs before rollout.

`readOnlyRootFilesystem` still requires writable mounts for sockets/tmp/caches the process genuinely uses. If a tool needs another cache path, choose a scoped path/mount and verify ownership; do not revert to root or mount `hostPath` to fix permission errors.

CPU/memory/tmp limits are resource controls, not RBAC grants/revocations. Size requests/limits for actual render workloads and concurrency; overly tight limits can cause OOM/timeouts that break syncing.

`RuntimeDefault`, non-root, dropping capabilities, and disallowing privilege escalation are standard runtime hardening layers. They do not prevent every impact from manifests produced by a malicious repo or every granted credential permission. See [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/).

## 7. Application controller has at least two permission planes

The controller must read/update Argo CD control data in the management cluster and must observe/write workloads in target clusters. When targets are external clusters, permissions there may come from cluster-registration credentials/identities, not just the ServiceAccount attached to the controller Pod.

| Connection | Principal to identify | Permission scope to inspect |
|---|---|---|
| Controller → management API | Controller ServiceAccount/identity | `Application`, `AppProject`, config, and reconciliation data |
| Controller → local workload API | Effective identity when using local cluster | Observe/apply rights at local target |
| Controller → remote workload API | Cluster registration bearer/exec/cloud identity | RBAC/access entries/provider policies at target cluster |
| Controller → `repo-server`/cache | Matching internal identity/channel | Permitted API calls/data reads for function |

Do not set `automountServiceAccountToken: false` on the controller merely because `repo-server` uses it. If the controller uses its in-cluster identity to talk to the management API, disabling the token without a replacement breaks its operation.

When targets use `execProvider`/cloud federation, check audiences, trust policies, and final roles/identities. Deleting a Kubernetes binding on the management cluster does not automatically revoke active cloud permissions or remote credentials.

Start from the exact resources/namespaces apps need, observable child resources, and chosen sync/prune lifecycle actions. Do not test only `Deployment` creation and conclude you have enough for `list`/`watch`, `patch`, health, or `delete` on prune.

RBAC reads also need classification: `get`/`list`/`watch` on `Secret` returns Secret contents, not just metadata. Reducing read rights must pair with suitable discovery/cache settings rather than arbitrarily stripping permissions and accepting broken observability as success.

## 8. Target RBAC lab using a dedicated identity

This lab tests permission design without registering credentials or modifying active controller permissions. Use context `target-lab` pointing to a test workload cluster; the operator has rights to create namespaces/RBAC and impersonate the test subject/groups. Do not use production credentials.

Save `target-rbac-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: argocd-auth-lab
---
apiVersion: v1
kind: Namespace
metadata:
  name: workloads-dev-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: argo-deployer-lab
  namespace: argocd-auth-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: argo-workload-writer
  namespace: workloads-dev-lab
rules:
  - apiGroups:
      - ""
    resources:
      - configmaps
      - services
    verbs:
      - get
      - list
      - watch
      - create
      - update
      - patch
      - delete
  - apiGroups:
      - apps
    resources:
      - deployments
    verbs:
      - get
      - list
      - watch
      - create
      - update
      - patch
      - delete
  - apiGroups:
      - apps
    resources:
      - replicasets
    verbs:
      - get
      - list
      - watch
  - apiGroups:
      - ""
    resources:
      - pods
    verbs:
      - get
      - list
      - watch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: argo-workload-writer
  namespace: workloads-dev-lab
subjects:
  - kind: ServiceAccount
    name: argo-deployer-lab
    namespace: argocd-auth-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: argo-workload-writer
```

Apply using the lab bootstrap account after verifying the scoped diff:

```bash
kubectl --context target-lab apply --dry-run=server -f target-rbac-lab.yaml
kubectl --context target-lab apply -f target-rbac-lab.yaml
```

This `Role` is an allow-list sample for the listed resources, not a full Argo CD installation RBAC or a complete list for all apps. It does not grant writing Secrets, RBAC, CRDs, Namespaces, Jobs, or `exec`. Add resources/subresources only after identifying business needs and evaluating impact.

Do not create a bearer token and print it for testing. Impersonation checks authorization decisions without placing ServiceAccount credentials into the terminal. However, the principal/groups must be accurate and the tester must hold impersonation rights; a tester permission error is not a subject deny result.

In Bash:

```bash
principal=system:serviceaccount:argocd-auth-lab:argo-deployer-lab
impersonation=(
  --as="$principal"
  --as-group=system:serviceaccounts
  --as-group=system:serviceaccounts:argocd-auth-lab
  --as-group=system:authenticated
)

kubectl --context target-lab auth can-i patch deployments.apps \
  -n workloads-dev-lab "${impersonation[@]}"
kubectl --context target-lab auth can-i list pods \
  -n workloads-dev-lab "${impersonation[@]}"
kubectl --context target-lab auth can-i create configmaps \
  -n workloads-dev-lab "${impersonation[@]}"
```

Expect `yes` for those three permissions if no other lab policy denies them. Next, check permissions that were not granted:

```bash
kubectl --context target-lab auth can-i get secrets \
  -n workloads-dev-lab "${impersonation[@]}"
kubectl --context target-lab auth can-i create rolebindings.rbac.authorization.k8s.io \
  -n workloads-dev-lab "${impersonation[@]}"
kubectl --context target-lab auth can-i create pods/exec \
  -n workloads-dev-lab "${impersonation[@]}"
kubectl --context target-lab auth can-i patch deployments.apps \
  -n workloads-stage-lab "${impersonation[@]}"
kubectl --context target-lab auth can-i create clusterroles.rbac.authorization.k8s.io \
  "${impersonation[@]}"
```

Expect `no` when no other bindings grant them. For the stage namespace, prepare a separate control namespace if testing live API operations beyond `can-i`; the lab does not require creating stage resources or reading real secrets.

If an expected `no` returns `yes`, search bindings by subject/groups and other permission sources. Do not try fixing it with a "deny" Role, because Kubernetes RBAC is additive and has no deny rules to override an allow binding. See [Kubernetes RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

This check does not yet prove the full controller works. Only afterward should you wire the identity into a lab cluster registration via the chosen mechanism and test discovery, compare, sync, and prune with a sample app before broader use.

## 9. Align namespace boundaries, discovery, and effective permissions

Cluster registrations can declare allowed namespaces and cluster-level resources. Example scope fields to consider in the lab registration declaration:

```yaml
namespaces: workloads-dev-lab
clusterResources: "false"
```

This is only a scope config fragment, not a complete Secret manifest to apply. Credentials/config/connections are provisioned separately and not printed in docs or plaintext Git. `clusterResources` applies when namespaces are constrained per the cluster registration model. See [Declarative cluster configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

Registration scope does not replace the identity's actual Kubernetes RBAC. If a bearer token still has `cluster-admin`, the UI showing one namespace does not prove the token cannot write elsewhere when used outside that flow.

When reducing `list`/`watch` rights, the controller may hit `Forbidden` for resources outside the allow-list. Supported Argo CD versions offer `resource.respectRBAC` to align resource watching with granted read permissions. `argocd-cm` config fragment:

```yaml
data:
  resource.respectRBAC: "strict"
```

Merge the field into your existing config source; do not overwrite the entire ConfigMap and drop other keys. This is a controller configuration change affecting operational scope; check your release and roll out per installation procedure.

In `strict` mode, permission to `create` `SelfSubjectAccessReview` at the inspected target API is required; `normal` mode skips that extra check. This feature grants no new permissions and does not replace testing `create`/`patch`/`delete`. See [Auto respect RBAC for controller](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#auto-respect-rbac-for-controller).

If the installation/target needs `SelfSubjectAccessReview`, bind the exact identity to resource `authorization.k8s.io/selfsubjectaccessreviews` with verb `create`; do not grant wildcard on the `authorization` API group just to clear `strict` errors. Test that permission separately before rollout.

Resource exclusions/inclusions can also narrow what is watched, yet they do not revoke credentials. A resource absent from cache/UI does not mean the identity lacks API rights over it.

Similarly, `can-i list` proves one verb in one scope; it does not prove `apply` or `delete` permissions are right. Keep a permission matrix per action and test the full lifecycle with non-sensitive lab resources.

## 10. `AppProject` and admission maintain application boundaries

A lab `AppProject` can restrict allowed config repos, destination namespaces, and resource kinds. Example using the `target-lab` registration's illustrative API server:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: constrained-workloads
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/constrained-workloads.git
  destinations:
    - server: https://api.target.example.test:6443
      namespace: workloads-dev-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: ConfigMap
    - group: ""
      kind: Service
```

Substitute the real registered cluster endpoint. Bootstrapping namespaces happens outside the app; do not add `CreateNamespace=true` or cluster-wide rights just to skip preparation in the lab.

`AppProject` is Argo CD's policy layer; target RBAC is Kubernetes' authorization layer. To bound both, narrow and verify both, because someone holding target credentials can call the API outside the `AppProject` path.

Permission to create/patch `Deployment` indirectly permits creating workloads via Kubernetes controllers. Even if the identity lacks `get Secret` or direct `create Pod`, a Deployment manifest can ask to mount Secrets or select a ServiceAccount in the namespace. Thus "cannot read Secrets via API" alone is not complete data isolation.

Admission/Pod Security and environment policies must restrict privileges, `hostPath`, host namespaces, `serviceAccount` selection, Secret references, and workload identities per chosen boundaries. A `Role` cannot express all spec-content constraints through resource/verb rules.

Bootstrap/platform apps needing to create CRDs, Namespaces, or RBAC belong in a different privilege domain from business apps. Separate principals/instances or approval flows appropriately; do not keep `cluster-admin` on all apps just because an infrastructure app occasionally needs cluster resources.

When teams do not share the same trust domain, evaluate separate instances/namespaces/clusters per requirements. `AppProject`, sidecars, and narrow Roles are necessary layers in many designs, yet do not by themselves certify complete multi-tenancy.

## 11. Restrict networking around actual job paths

Tabulate traffic before writing policies:

| Component/Pod | Typically required destinations by design | Destinations to review if unused |
|---|---|---|
| `repo-server`/CMP Pod | Repos/registries/charts/dependencies, DNS, Redis, and needed internal flows | Workload APIs, cloud metadata/providers unrelated to function |
| Application controller | Management API, target APIs, `repo-server`/cache, DNS | Git push endpoints or arbitrary Internet |
| CMP with provider identity | Scoped provider endpoint plus permitted Pod flows | Any other secret stores or admin APIs |
| Operators / administrators | Authorized API/admin paths | Broad direct access to Redis/`repo-server` |

This is an inventory table, not a default allow-list for every installation. Plugins with custom dependencies, HA/sharding networks, DNS, and auth proxies must be verified from the real deployment.

Standard Kubernetes `NetworkPolicy` selects Pods and IPs/ports; it does not inspect URL paths or Git repository permissions. If FQDN/proxy/path policies are needed, use corresponding infrastructure capabilities and test explicitly; do not put hostnames into `ipBlock` as if Kubernetes resolves domains dynamically.

Verify CNI policy support and enforcement. Keep valid flows working while testing disallowed lab endpoints; checking that policy YAML exists is insufficient. See [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

`repo-server` and CMP in the same Pod inherit the union of the Pod's network permissions. If a plugin should not reach an endpoint `repo-server` must reach, Pod-level `NetworkPolicy` cannot separate the two processes; consider architectural changes or per-task credential/provider scoping to limit impact.

Networking does not replace RBAC: reaching an API does not mean having permission to create resources, and network blocking does not revoke tokens. Maintain both identity scoping and purpose-built egress so one failing layer does not open full access.

## 12. Verify `repo-server`/CMP before and after rollout

Inspect final manifest sources and live Pods, including init containers and admission mutations. A correctly rendered patch does not guarantee an operator did not overwrite it or admission did not inject another credential.

| Check | Expected in render-only plugin template |
|---|---|
| Default auto-mounted token | Absent when API access is unnecessary |
| Explicit credentials/identities | Only needed sources; no controller kubeconfigs |
| `repo-server` and CMP tmp | Two separate volumes |
| Root filesystem and UID | Non-root, bounded writable paths |
| Git credential sharing | Disabled if plugin does not need it |
| Pod network | Only approved flows for the whole Pod |
| Render | Correct output and nonzero on errors, no secret leaks |

Example checking the default token path without printing contents, after selecting the exact lab Pod/container:

```bash
kubectl --context management -n argocd exec pod/REPO_SERVER_POD \
  -c kustomize-restricted -- \
  sh -c 'test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token'
```

Substitute the Pod name and confirm the lab image contains a shell. Do not add shells/tools to production just to run this check. The check covers only the default path; inspect projected tokens, secret files, and cloud identities at other paths via source/Pod specs.

You can check `repo-server` SA Kubernetes permissions via impersonation on the management cluster as in section 8. If the design grants no Secret/apply rights, expected results are `no` for those actions after accounting for all groups/bindings. `can-i` evaluates the identity when used, distinct from evidence of whether the token is delivered into the container.

To test CMP, use a lab repo with `kustomization` and a non-secret ConfigMap. The Application declares plugin name `kustomize-restricted-v1` per section 4 config, inside a restricted project/destination. Check baseline render, update ConfigMap contents and re-render, and test bad input to confirm `generate` fails rather than returning a successful empty stream.

If a read-only filesystem causes cache/socket write errors, identify the exact path needing writes and ownership. Do not solve it by running as root, enabling `privileged`, mounting host filesystems, or copying controller credentials into the sidecar.

## 13. Privilege-reduction rollouts with clear rollback checkpoints

Permission changes should be verified on a lab instance/cluster or selected app scope, then expanded based on evidence. A rollout can proceed as follows:

1. Save current config sources/versions and a matrix of permissions to keep/remove without exporting credentials into reports.
2. Build `repo-server`/CMP from a release-matched base, render the final config, and verify volumes/tokens/`securityContext`.
3. Create narrow target identity/roles in the lab and run both allow and deny `can-i` checks.
4. Coordinate cluster registration scope, discovery/`respectRBAC`, and `AppProject` per installation.
5. Verify refresh/compare, sync a lab resource, modify config, watch health, and prune a lab resource allowed to be deleted.
6. Monitor logs/metrics and audits around rollout time; restore any genuinely missing permissions only with evidence.
7. Deploy to a small scope, confirm out-of-scope apps suffer no disruption, then expand.

Do not prune real apps just to test `delete` permissions. Use a lab ConfigMap with clear naming/ownership and proper Git source, inspect diffs, and confirm impact before sync/prune.

Rolling back permission/runtime config requires prior sources and an operator authorized to restore. Do not create an unexpiring temporary wildcard binding and forget to revoke it. If emergency privileges are needed per runbook, record owner, expiration, reason, and post-incident revocation verification.

When Argo CD manages itself, preserve a controlled bootstrap/recovery path so an RBAC change does not lock out fixing configurations. Do not give workload applications rights to expand control-plane RBAC just to avoid managing a recovery path.

New versions or new CRDs can widen wildcard expectations; allow-list templates must be updated intentionally as capabilities change. After upgrades, re-run relevant checks rather than just confirming controller Pods are Running.

## 14. Diagnose missing permissions without blindly restoring broad access

| Symptom | Check first | Remediation direction |
|---|---|---|
| `repo-server`/CMP fails to render | Tools, file paths, writable tmp/cache, dependency egress | Fix exact input/writable path/connectivity |
| Plugin cannot clone dependency | Repo URL, Git rights, and `provideGitCreds` if needed | Grant read to exact repo; do not mount admin tokens |
| Controller fails reading Applications | Management identity/token/RBAC | Fix needed control rights on management cluster |
| Remote cluster `Unauthorized` | Credentials/exec/cloud trust/audience | Fix authentication for exact target identity |
| Remote cluster `Forbidden` | Resource/verb/namespace and target bindings | Add exact needed permission backed by evidence |
| Repeated `list`/`watch` `Forbidden` | Registration scope, read RBAC, `respectRBAC`/exclusions | Reconcile discovery rather than blindly ignoring watch errors |
| Sync creates yet update/prune fails | `patch`/`update`/`delete` or separate resource/subresource | Test full lifecycle in the lab |
| `AppProject` rejects resource | Source/destination/kind in project | Review app policy; do not confuse with target RBAC |
| Secret read `no` yet app uses Secret | Deployment/Pod spec and admission | Understand indirect access via workloads; enforce content policies |
| Narrow new Role yet `can-i` still `yes` out of scope | Other bindings/groups/cloud identities | Revoke exact source of excess privilege |
| Network policy exists yet traffic passes | CNI, selectors, other allow policies, shared Pod | Verify real networking and topology |

Distinguish authentication, authorization, Argo CD policy, and runtime/container errors. They are not fixed with the same action. For instance, wrong TLS/credentials are not solved by RBAC wildcards; wrong file permissions are not solved by `cluster-admin`.

Logs/`can-i`/audits confirm principals, scopes, resources, and verbs—not to dump bearer tokens or decrypted manifests. Keep error types, timestamps, app/revisions, and target identity references within needed reporting bounds.

"No errors" is also insufficient if resources were dropped from discovery/cache and are no longer tracked. Verify health/sync of desired resources while out-of-scope permissions remain denied per design.

## 15. Completion criteria and maintaining least privilege

A privilege-reduction setup meets its goal when it has evidence for both preserved functions and removed capabilities:

- `repo-server` carries no unneeded Kubernetes tokens/apply rights, and Git credentials match read scope.
- Plugins have only needed tools, inputs, volumes, and credentials; separate tmp, appropriate UID/runtime, and share no more than the protocol requires.
- Controller identities on management and each target are distinguished rather than inferring remote rights from one local ServiceAccount.
- Target permissions are bounded by namespace/resource/verb, with verified registration scope, `AppProject`, and admission.
- `can-i` covers both allows and denies across all bindings/groups, not just reading a single Role YAML.
- Lab render, compare, sync, health, and prune continue to work, with clear investigation paths for errors/excess rights.
- Networking, credentials/providers, debug, and backups create no privilege paths outside the chosen scope.

The lab is complete when you create a dedicated target identity, verify the expected permission matrix, and explain why `Deployment` creation rights still require workload content-protection policies. When connected to a real lab instance, add app lifecycle and post-hardening render/CMP evidence.

Least privilege is the ongoing work of maintaining the contract between function and access scope. Every time a plugin, dependency, target cluster, or new resource is added, revisit identities, credentials, volumes, networking, and permissions rather than widening wildcards just to keep operations running.