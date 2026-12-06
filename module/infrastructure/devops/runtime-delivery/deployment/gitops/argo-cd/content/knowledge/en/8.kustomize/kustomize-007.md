# Managing Remote Bases and Access Permissions for Dependent Sources

An Application can clone its configuration repository successfully and still fail to generate manifests. With Kustomize, the cause may lie in a remote base: the build process must fetch additional configuration from another repository using the network, credentials, and tools of the `repo-server` environment.

A remote base must be managed as a deployment dependency. This lesson focuses on declaring the source, pinning revisions, identifying which identity is actually used, and choosing an appropriate strategy when a dependency requires separate credentials.

The example uses two Git repositories and a ConfigMap. URLs, ref names, and credentials are illustrative data; no running workload is needed to inspect structure and rendering results.

## 1. Remote Bases Execute During the Render Step

Simple flow:

~~~mermaid
flowchart LR
    A["Application points to config repository"] --> B["Repo-server fetches config revision"]
    B --> C["Kustomize reads overlay"]
    C --> D["Fetches remote base from another repository"]
    D --> E["Combines resources and patches"]
    E --> F["Desired manifests"]
    F --> G["Argo CD compares with cluster"]
~~~

Successfully connecting to the primary repository confirms only part of the path. Kustomize can still fail while fetching the base, resolving the ref, locating the directory, or resolving nested dependencies inside the base.

A remote base is not another Application synced first by Argo CD. It supplies input documents for the build of the Application under consideration.

Distinguish clearly:

| Source or Dependency | Who Accesses It? | When |
| --- | --- | --- |
| Primary repository of Application | Argo CD source-fetching and rendering components | When preparing source |
| Git remote base | Kustomize/Git in the rendering environment | During build |
| Container image | Kubelet/container runtime via workload config | When running Pods |
| External service APIs | Application or Job | While workload runs |

A Pod's `imagePullSecret` does not grant `repo-server` permission to fetch remote bases. Likewise, kubeconfig access to the cluster does not substitute for Git read permissions.

## 2. Read Repository URL, Directory, and Ref Correctly

A Git remote base reference has the form:

~~~yaml
resources:
  - 'https://git.example.com/platform/k8s-bases.git//apps/orders/base?ref=v1.4.2'
~~~

In the example:

- `https://git.example.com/platform/k8s-bases.git` is the Git repository URL.
- `//apps/orders/base` selects the Kustomization directory inside the repository.
- `ref=v1.4.2` selects the Git ref used to fetch content.

Kustomize supports remote directories over HTTPS or SSH Git URLs with the appropriate path and query parameters. `ref` can be a branch, tag, or full commit hash that the Git server allows fetching; short hashes are not supported in documented remote ref syntax. See [Kustomize remote targets](https://github.com/kubernetes-sigs/kustomize/blob/master/examples/remoteBuild.md).

The `//` delimiter after the repository differs from the double slash in `https://`. Placing the delimiter in the wrong spot can cause Kustomize to treat the directory as part of the repo name or fail to locate the Kustomization.

Quoting the URL clarifies it as a YAML string, especially when adding queries like `&submodules=false`. Quoting a URL does not encrypt credentials or make the source more trustworthy.

This lesson covers Git remote bases. A URL serving a raw YAML file directly has different fetch mechanics and access conditions; do not assume all HTTP URLs follow the same clone workflow and credential model.

## 3. Pin Dependency Revisions Independently of the Application Revision

Suppose the Application uses:

~~~yaml
source:
  repoURL: https://git.example.com/teams/orders/runtime-config.git
  targetRevision: main
  path: environments/dev
~~~

And the Kustomization inside uses a remote base `?ref=main`. Those are two different branches in two different repositories. They do not stay commit-synchronized or get merged into a single revision by Argo CD.

Even when an Application pins the primary repository to a commit, the remote base can still change if it tracks a mutable branch. To reproduce a render, record the revision of every input that can affect it.

Commit-pinned form:

~~~yaml
resources:
  - 'https://git.example.com/platform/k8s-bases.git//apps/orders/base?ref=REPLACE_WITH_FULL_BASE_COMMIT_SHA'
~~~

This template contains a placeholder. Replace it with a verified full commit SHA from the base repository before building. Do not use an abbreviated hash simply because it is unique on your personal machine.

| Ref Choice | Operational Consequence |
| --- | --- |
| Branch | Can receive new content without editing the overlay reference |
| Tag | Easy to tie to releases; requires policy to prevent moving tags |
| Full commit | Identifies exact Git content; still requires repository and commit to remain fetchable |

Pinning a commit does not prove the source was reviewed or its publisher is trusted. It preserves content identity once a dependency has been chosen.

If that base itself references another remote base via a branch, the dependency chain is not fully pinned. Follow the reference graph to the real leaf inputs.

## 4. Self-Contained Two-Repository Example

Base repository:

~~~text
k8s-bases/
└── apps/
    └── orders/
        └── base/
            ├── kustomization.yaml
            └── configmap.yaml
~~~

`apps/orders/base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
~~~

`apps/orders/base/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
data:
  LOG_LEVEL: info
  AUDIT_ENABLED: "false"
~~~

Application configuration repository:

~~~text
runtime-config/
├── environments/
│   └── dev/
│       ├── kustomization.yaml
│       └── patch-environment.yaml
└── applications/
    └── orders-dev.yaml
~~~

`environments/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - 'https://git.example.com/platform/k8s-bases.git//apps/orders/base?ref=REPLACE_WITH_FULL_BASE_COMMIT_SHA'

namespace: orders-dev

patches:
  - path: patch-environment.yaml
    target:
      version: v1
      kind: ConfigMap
      name: orders-runtime
~~~

`environments/dev/patch-environment.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
data:
  LOG_LEVEL: debug
  ENVIRONMENT: dev
~~~

The expected output is ConfigMap `orders-runtime` in `orders-dev`, with `LOG_LEVEL: debug`, `ENVIRONMENT: dev`, while keeping `AUDIT_ENABLED: "false"` from the base.

The primary repository stores only environment differences and dependency references. It is not self-contained enough to build when the base source is unreachable.

## 5. Application and Credentials of the Primary Repository

Sample Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/teams/orders/runtime-config.git
    targetRevision: main
    path: environments/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

The example does not enable auto-sync. The destination namespace must be prepared, and the project must permit the source, destination, and ConfigMaps.

For a private primary repository over HTTPS, the Secret may be structured as:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-runtime-config
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://git.example.com/teams/orders/runtime-config.git
  username: orders-config-reader
  password: REPLACE_WITH_READ_ONLY_TOKEN
~~~

The Secret contains illustrative placeholders only. Real tokens must be issued and managed using your environment's secret mechanism, never committed in plaintext. The `orders-config-reader` identity in this example is expected to have read access on both the primary repository and the base repository on the Git provider.

What matters is the **credential selected for the Application's repository**, not an arbitrary Kubernetes Secret named after another repository. A separate Secret stored for the base does not create an automatic identity-switching mechanism when Kustomize fetches dependencies.

## 6. Understand Credential Inheritance Limits

Per Argo CD documentation, private remote bases using HTTPS username/password or SSH private keys can inherit credentials from the Application's repository. This works when the remote base uses the same credentials or matching private key. It does not automatically look up different credentials from other repositories registered in Argo CD. See [Private Remote Bases](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#private-remote-bases).

Matrix for reasoning:

| Primary Repo and Base | What to Check |
| --- | --- |
| Both public | Network, trust, URL, ref, and buildability |
| Primary private, base private using same identity | Does that identity have read access to both repos and compatible inheritance? |
| Primary private, base private needing different identity | Do not expect Argo CD to auto-select a separate base Secret |
| Primary public with no credentials configured, base private | No valid identity to inherit from an unauthenticated public connection |
| Base uses another private dependency | Permissions and access mechanism must cover the entire dependency chain |

Same host does not imply same permissions. A token or deploy key issued for repository A may not have read access to B. Sharing a username also does not prove the same credential or scope applies.

If using another authentication mechanism such as Git provider apps, workload identity, or client certificates, verify remote-base support in your version and actual fetch path. Do not generalize descriptions of username/password or SSH keys into guarantees for every credential type.

Credential templates help Argo CD match credentials for primary repositories. They do not turn all repository Secrets in the cluster into a credential store for Kustomize to look up per dependency.

## 7. Git Permissions, Trust, Network, and Deployment Permissions Are Separate Layers

A successful base fetch requires multiple conditions to hold simultaneously:

1. `repo-server` resolves and connects to the Git host.
2. The client trusts the TLS server certificate or SSH host key.
3. Credentials authenticate successfully.
4. The Git provider grants the identity read access to the repository and ref.
5. Kustomize locates the directory and builds cleanly.

Kubernetes RBAC and AppProjects govern the later deployment phase; they do not grant Git read access.

For HTTPS with private CAs, configure trust properly in Argo CD. Repository CAs are managed via `argocd-tls-certs-cm`. For SSH, known host keys are managed via `argocd-ssh-known-hosts-cm`. See [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Do not treat a CA error by expanding token scope. Do not treat a repository permission error by disabling TLS verification. When using custom tooling or custom dependency fetchers, confirm they actually honor the configured trust store.

Your laptop network differs from `repo-server`'s network. Proxies, DNS, firewalls, or NetworkPolicies may allow the primary repository while blocking the base host. If a base depends on a third host, include that host in your dependency diagram rather than inspecting only the first two URLs.

When a Git host rotates certificates or SSH keys, verify and update trust from an authoritative source. Do not blindly trust whatever key is seen on the wire just to make builds pass.

## 8. Repository Allow-Lists Do Not Filter the Full Dependency Chain

Argo CD security documentation notes that repository allow-lists only restrict the initial repository cloned. Kustomize capabilities like remote bases can follow additional repositories outside that list. See [Remote bases and Helm chart dependencies](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#remote-bases-and-helm-chart-dependencies).

Consequence: someone with commit access to a trusted repository can alter dependency references and change the rendered resources. Therefore, when reviewing a pull request, remote base URLs and refs are also deployment-critical content to check.

Do not interpret `sourceRepos` as an automatic allow-list for every Git URL Kustomize fetches downstream. It still governs the Application source, but it does not replace dependency controls.

A sound design can combine:

- Restricting who can modify source references and requiring appropriate reviews.
- Pinning approved refs and retaining provenance records.
- Scoping Git read permissions strictly to required repositories.
- Controlling egress from the rendering environment per architecture.
- Using internal mirrors or vendored content when permission boundaries must be separated.

Credential inheritance is another reason to scrutinize dependency sources. Never embed tokens in URLs inside `resources`; URLs can appear in Git, error logs, and operation history.

## 9. When a Dependency Truly Needs Different Credentials

If the primary repository and base belong to two permission domains that cannot share an identity, change how the dependency is supplied rather than adding a base Secret and retrying syncs.

Options:

| Option | Benefit | Ongoing Management |
| --- | --- | --- |
| Identity granted read access to a defined set of repos | Keeps direct remote bases if inheritance fits | Scope, revocation, and trust boundary |
| Vendor the base into the config repository | Build needs no second Git credential | Update workflow and upstream traceability |
| Mirror the base to an accessible internal source | Maintains active distributed source | Mirror syncing, permissions, and refs |
| CI fetches each source with separate credentials and outputs verified inputs | Decouples dependency fetching from `repo-server` | Artifacts, provenance, and promotion pipeline |

These are architectural choices, not automatic features enabled by a Secret. Choose based on organizational boundaries and operational requirements.

A CI pipeline may hold two separate identities to assemble a configuration package. That does not mean both credentials should be placed as global environment variables across all Applications in `repo-server`.

Do not issue broad org-wide admin tokens just to bypass an auth error on one base. If sharing an identity, document the exact set of repositories it may read and verify the provider enforces that scope.

## 10. Vendoring Dependencies While Preserving Traceability

A vendored structure:

~~~text
runtime-config/
├── vendor/
│   └── orders-base/
│       ├── kustomization.yaml
│       ├── configmap.yaml
│       └── upstream-metadata.yaml
└── environments/
    └── dev/
        ├── kustomization.yaml
        └── patch-environment.yaml
~~~

The overlay switches to:

~~~yaml
resources:
  - ../../vendor/orders-base
~~~

`upstream-metadata.yaml` can record process metadata, for example:

~~~yaml
upstreamRepository: https://git.example.com/platform/k8s-bases.git
upstreamPath: apps/orders/base
upstreamCommit: REPLACE_WITH_VERIFIED_COMMIT
importedFor: orders
~~~

This metadata file is not a Kubernetes resource and must not be listed in Kustomization `resources`. It supports updates, reviews, and traceability.

Update workflows should pull a specific upstream revision, diff contents, build dependent overlays, and review changes. Avoid silently editing vendored copies without documenting deviations from upstream.

Vendoring a base does not guarantee completely offline builds. If vendored content still contains remote resources, remote components, submodules, or network-calling plugins, address those dependencies as well. Inspect the input graph rather than assuming a `vendor` directory makes it self-contained.

## 11. Test Dependencies Beyond Caches and Personal Environments

Local build:

~~~powershell
kustomize version
kustomize build ./environments/dev
~~~

If using Kustomize embedded in `kubectl`:

~~~powershell
kubectl version --client
kubectl kustomize ./environments/dev
~~~

A remote build touches the network even when not applying to a cluster. It can also leverage credential helpers, SSH agents, `known_hosts`, and proxies on your personal machine. Success on a laptop does not prove `repo-server` shares the same conditions.

You can check published refs in an authorized environment:

~~~powershell
git ls-remote https://git.example.com/platform/k8s-bases.git 'refs/heads/main' 'refs/tags/v1.4.2' 'refs/tags/v1.4.2^{}'
~~~

For annotated tags, distinguish the tag object from the commit the tag points to. Take the verified full commit to pin, rather than randomly grabbing the first hash line in the output.

The Git command above checks only under the identity and environment where it runs. It does not validate overlay patches or resulting Kubernetes manifests.

When verifying credential rotation or incident recovery, ensure a fresh, evidenced source read. Caches holding old manifests can make a view look normal even after new fetch permissions are broken. Do not wipe caches broadly as a default step; use the appropriate Application refresh mechanism and observe results.

## 12. Read Output from Argo CD Layer by Layer

Reference commands:

~~~powershell
argocd repo list
argocd app get orders-dev
argocd app get orders-dev --hard-refresh
argocd app manifests orders-dev
argocd app diff orders-dev
~~~

Separate conclusions:

- Primary repo connects: does not verify the remote base is readable.
- No manifest generation errors: verify whether desired content is correct.
- Desired manifests are right: does not verify live is synced.
- Sync succeeded: assess resources and application behavior against operational goals.

On Applications with auto-sync enabled, a refresh detecting changes can trigger a sync under active policies. Use a test Application without auto-sync when simply testing dependencies.

If errors occur, read the specific message from the manifest generation step. Auth or base checkout failures happen before valid desired manifests exist. Granting broader Kubernetes apply permissions will not fix a Git fetch failure.

For rendering errors, do not enable `allowEmpty` or force sync as a general workaround. The goal is restoring valid inputs so Argo CD generates the intended resource set.

Information to record includes Application, source revision, dependency URL/ref, timestamp, tool, and sanitized errors. Never attach tokens, private keys, or full repository Secrets.

## 13. Triage Remote Base Errors

| Error or Observation | Possibility to Check | Remediation |
| --- | --- | --- |
| Primary repo connects; build reports auth error on base | Inherited credential lacks access or base needs different identity | Identify primary repo identity and provider permissions |
| Added separate Secret for base, still fails | Assumed automatic per-dependency credential lookup | Review integration limits; choose a suitable dependency delivery model |
| Repository not found | Wrong URL, missing permissions, or provider hides private repo | Test with intended identity, not just personal account |
| Ref cannot be fetched | Wrong ref, short hash, or unreachable commit | Verify full ref/commit and server fetchability |
| Kustomization not found | Wrong path after `//` or ref content differs from expected | Inspect directory layout at exact revision |
| `x509` or certificate error | CA, hostname, or trust chain | Update trust for exact host and verify certificate |
| Host key verification failed | Missing known host or changed key | Verify host key, then update trust source |
| `Permission denied (publickey)` | SSH identity or repo permission | Check inherited key and read permissions |
| Timeout | DNS, network, proxy, Git server, or time limits | Identify which phase stalls before raising timeouts |
| Build works only on laptop | Personal environment has different agent/helper/permissions | Compare against actual rendering environment |
| Root and base look right, error on another URL | Nested dependency or submodule | Expand source graph and verify permissions at that tier |
| Desired changes despite unchanged root commit | Mutable dependency ref or external input | Check revision chain, pin, and rebuild with traceability |

Kustomize provides fetch query options like `timeout` and `submodules` depending on version. Only adjust timeouts after identifying where it waits; Kustomize limits and Argo CD rendering timeouts are separate layers.

Do not assume a new token fixes trust, or a new CA grants permissions. Tracking checks layer by layer avoids changing multiple settings without knowing which one resolved the issue.

## 14. Updating, Rolling Back, and Rotating Dependency Credentials

**Updating the base:** update the ref in the configuration repository via a reviewable change. Build all overlays referencing it, inspect added/removed resources and changed fields. Once approved, deploy per environment policy.

**Rollback:** revert references and related patches together to a known-good input set. If you revert only the base ref while patches were already updated for a newer schema, the old combination may fail to build. Keep references and compatible configurations paired.

**Credential rotation:** inventory Applications and dependencies using the old identity, issue the new credential with needed scopes, update the authoritative Secret source, and verify a fresh fetch. Revoke the old credential only after confirming the path per runbook.

**Changing base permissions:** before switching a repository from public to private or changing owning groups, check dependent Applications. A Git access change can break many renders even when Application repositories remain untouched.

**Retaining old sources:** pinning a commit cannot enable rollback if the repository is deleted or the commit is no longer fetchable. Mirror, retention, and backup policies must match deployment retention needs.

These actions belong to dependency and access management. They do not require deleting running workloads just to prove a base can be re-fetched.

## 15. Controlled Lab Exercise

Prepare two test repositories matching the lesson structure. Use ConfigMaps to avoid external image and application dependencies.

Perform in order:

1. Commit the base, record the full commit SHA, and replace the placeholder in the overlay.
2. Build the `dev` overlay and verify all three data values and the namespace.
3. Create a test Application pointing to the config repository, with auto-sync disabled.
4. Inspect manifests generated by Argo CD and compare against local output.
5. Make a new commit in the base without changing the overlay ref; verify the pinned input still renders old content.
6. Update the ref via a reviewed change and observe the diff.
7. If testing a private base, use an identity granted read access to both repositories as planned.
8. Document the chosen strategy if the base strictly requires separate credentials incompatible with inheritance.

You can safely test a non-permission failure by putting a wrong base path on a test branch, observing the error, and reverting. If testing permission failures, use only dedicated lab identities and repositories; never revoke active system credentials.

You should be able to explain:

- Why `repo list` succeeding does not prove a remote base is valid?
- Which credential is expected to fetch the base?
- Why adding another repository Secret may not resolve the error?
- What roles the root commit and base commit play?
- What scope the repository allow-list protects?
- When vendoring or mirroring fits better than direct remote fetching?

Dependency profile template:

~~~text
Application:
Primary repository/revision/path:
Remote base repository/path:
Pinned full commit:
Nested dependencies:
Credential identity and owner:
Provider read scope:
TLS/SSH trust source:
Repo-server network path:
Kustomize version:
Fetch and render validation:
Update/rollback procedure:
~~~

This lesson is complete when you can trace every source used during rendering, identify exact permissions in the `repo-server` environment, and reproduce output from the recorded revision set.