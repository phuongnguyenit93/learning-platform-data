# Scoping Repository or Cluster Credentials to a Project

In a shared Argo CD instance, each project may need dedicated repository and cluster connections. Project-scoped repositories/clusters associate a connection registration with an AppProject, supporting scoped management and usage. However, the `project` field does not narrow tokens on the Git provider, does not replace Kubernetes RBAC, and does not turn Secrets into a secret store isolated from control plane administrators.

To design properly, separate three questions: which sources/destinations a project may reference, which connection and credentials Argo CD selects, and what permissions those credentials hold in external systems. This lesson explains those layers, implicit permissions carried by scoped resources, and then builds a lab verifying two projects using prepared harmless sources.

## 1. Four scope layers to distinguish

| Layer | Example | What it controls |
|---|---|---|
| AppProject source/destination policy | `sourceRepos`, `destinations` | Sources and destinations an Application may use under effective policy |
| Connection registration scope | `project: alpha-cred-lab` in repository/cluster Secret | Relationship between registration and project, and related Argo CD decisions |
| Management permissions via Argo CD API | `repositories, create` or `clusters, update` | Who can add/edit/delete connections within scope |
| External credential permissions | Read-only Git token for one repo; namespace-limited Kubernetes RoleBinding | What external systems actually permit credentials to do |

Do not infer from one layer that the other layers are sound. A repository scoped to Alpha whose token has write access to many repos is still a credential broader than needed. A cluster scoped to Alpha using high-privilege credentials still retains those high privileges in Kubernetes if used outside Argo CD's control layer.

```mermaid
flowchart LR
    U[User or automation] --> R[Argo CD RBAC managing connections]
    R --> E[Repository or cluster registration with project]
    A[Application and AppProject] --> E
    E --> C[Actual credentials]
    C --> X[Git provider or Kubernetes API]
```

## 2. How is a project-scoped repository represented?

Repository connections use a Secret with the `repository` type label. The project sits in Secret data, not in a namespace or custom label.

Example **illustrative template**, without valid credentials to apply:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: alpha-lab-repository
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  name: alpha-lab-config
  project: alpha-cred-lab
  url: https://git.example.com/alpha/credential-scope-lab.git
  username: "<INJECT_IDENTITY_FROM_APPROVED_SECRET_PROCESS>"
  password: "<INJECT_READ_ONLY_CREDENTIAL_FROM_APPROVED_SECRET_PROCESS>"
```

Bracketed strings are placeholder illustrations, not test credentials to copy into a cluster. In real systems, operators supply credentials through an approved secret workflow; do not commit plaintext tokens just because the config repo is private.

Argo CD documentation describes repositories with `project` being used according to the corresponding project relationship. The CLI also has `--project` when adding a repository. [Argo CD: Project scoped Repositories and Clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

Command shape, without needing to pass credentials directly on the command line:

```text
argocd repo add <REPOSITORY_URL> --project <PROJECT_NAME> ...
```

An Application's project is `spec.project`, distinct from the `argocd` namespace storing Secrets. Moving a Secret to a workload namespace does not create a project scope for an installation connection.

### Scoped repositories affect effective source policy

This is not just a UI filter label. In current project evaluation, repositories bound to a project are added to the set of source repositories during evaluation. Permission to self-register repositories can therefore expand the sources a project uses, even if the initial AppProject file does not list that URL. [Source code: GetAppProjectByName](https://github.com/argoproj/argo-cd/blob/stable/util/argo/argo.go).

Inspect effective policy and deny rules if any, rather than reading `spec.sourceRepos` in YAML alone and concluding no sources are allowed. Connection registration permission is a source-scope-affecting permission, not merely a token-entry task.

## 3. Scoped credentials are not a URL blacklist

A connection scoped to Alpha does not mean that URL is strictly forbidden to all other projects. Check:

- Is the repository public or readable without credentials?
- Does an unscoped connection exist for the same URL?
- Does a credential template match the URL prefix?
- Does another project's source policy allow the URL?
- Do chart dependencies or remote bases create another access path?

For example, Beta reading a public repo via a path requiring no Alpha token—when Beta's source policy allows it—does not prove Beta used Alpha's scoped credential.

Current repository lookup prefers project-matching connections and has a fallback path to unscoped connections when appropriate. If a repository lacks dedicated credentials, Argo CD may also supplement from templates. [Repository lookup source](https://github.com/argoproj/argo-cd/blob/stable/util/db/repository_secrets.go), [credential supplementation source](https://github.com/argoproj/argo-cd/blob/stable/util/db/repository.go).

### `repository` vs. `repo-creds`

| Secret type | Role |
|---|---|
| `argocd.argoproj.io/secret-type: repository` | Registers a repository connection, optionally with `project` and dedicated credentials |
| `argocd.argoproj.io/secret-type: repo-creds` | Credential template matching URL prefix for credential selection |

Do not assume arbitrarily adding `project` to `repo-creds` creates the same project-scoped repository semantics. Use connection types/fields supported by your version and verify negative cases.

Templates match by prefix; longer matching prefixes take precedence per documentation. A broad prefix can serve more repos than intended if the token also holds corresponding permissions. [Argo CD: Credential templates](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#credential-templates).

Use Argo CD scopes to govern project relationships while using Git credentials authorized to read only required repos. When verifying, identify **which credential path was used**, not merely that the URL was reachable.

## 4. Project-scoped clusters and implicit destinations

Cluster connections use a Secret with the `cluster` label. Example template without valid credentials:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: alpha-lab-cluster
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: cluster
type: Opaque
stringData:
  name: alpha-target-lab
  project: alpha-cred-lab
  server: https://alpha-kube.example.com:6443
  namespaces: alpha-cred-lab
  clusterResources: "false"
  config: |
    {
      "bearerToken": "<INJECT_LAB_CREDENTIAL_FROM_APPROVED_SECRET_PROCESS>",
      "tlsClientConfig": {
        "insecure": false,
        "caData": "<INJECT_BASE64_CA_CERTIFICATE>"
      }
    }
```

Depending on the environment, credentials may use cloud/exec mechanisms or certificates instead of bearer tokens. Do not generate new tokens or disable TLS verification just to finish the exercise. [Argo CD: Declarative Setup — Clusters](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

| Field | Meaning to verify |
|---|---|
| `project` | Binds the cluster registration to an AppProject |
| `server` | Kubernetes API endpoint |
| `name` | Cluster registration name in Argo CD |
| `namespaces` | List of namespaces the connection is configured to manage/watch per Argo CD mechanics |
| `clusterResources` | Controls handling of cluster-scoped resources when `namespaces` is restricted |
| `config` | Connection method, authentication, and TLS/credential settings |

`namespaces` and `clusterResources` do not create RoleBindings in the target cluster. Actual credentials still need appropriate Kubernetes permissions; a scope-limiting Argo CD field does not replace least privilege in the target system.

### Additional destinations during project evaluation

Project-scoped clusters can add implicit destinations. If the cluster Secret omits `namespaces`, implicit destinations can be all namespaces. If a list is provided, those namespaces are added. These implicit entries do not necessarily appear in the AppProject's declarative spec/UI. [Argo CD: Implicit Destinations](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

```text
AppProject YAML has destinations: []
    + cluster connection scoped to project
    + connection has no namespaces restriction
    -> cannot conclude the project has no valid destinations
```

Do not treat declared destinations and cluster scopes as always forming a simple intersection of two independent sets. Inspect the augmented effective project and other deny rules/permissions. Someone allowed to register a cluster with broad namespaces can expand the project's destination scope.

## 5. Enforcing use of project-owned clusters only

```yaml
spec:
  permitOnlyProjectScopedClusters: true
```

This field enforces that Applications only deploy to clusters bound to the same project. It does not create connections/credentials. Without an appropriate scoped cluster, enabling it can leave existing Applications without valid destinations. [Argo CD: permitOnlyProjectScopedClusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

| Scenario | What to understand |
|---|---|
| Alpha has an Alpha-scoped cluster | Alpha can receive implicit destinations matching the connection |
| Beta has an explicit destination pointing to Alpha's cluster, without requiring same-project scope | Do not assume the `project` field on the cluster alone blocks all cross-project usage |
| Beta enables permit-only, target does not belong to Beta | Blocked by cluster membership condition, even when explicit destination matches |

To ensure two projects only use their own clusters, design matching policies for both and check target credential permissions, rather than toggling one flag on Alpha alone.

### Do not duplicate the same server assuming per-project credential isolation

Target cluster lookup involves registered `server`/`name`. Do not create two cluster Secrets with the same API server and different projects assuming each Application will reliably pick separate credentials like repository lookup. Verify supported registration models for your version and endpoint/name uniqueness; duplicate registrations can cause errors or unintended selection.

If two teams share a Kubernetes cluster yet need separate deployment principals, evaluate appropriately scoped credentials, version-appropriate impersonation, or a suitable control plane architecture. Do not rest security boundaries on an unverified lookup assumption. [Argo CD: destination resolution](https://github.com/argoproj/argo-cd/blob/stable/util/argo/argo.go), [Sync using impersonation](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-sync-using-impersonation/).

## 6. Self-service permissions must be restricted by object

Argo CD RBAC provides `repositories` and `clusters` resources for managing connections. Example illustrative policy allowing only two specific entries:

```csv
p, role:alpha-connection-manager, repositories, get, alpha-cred-lab/https://git.example.com/alpha/credential-scope-lab.git, allow
p, role:alpha-connection-manager, repositories, create, alpha-cred-lab/https://git.example.com/alpha/credential-scope-lab.git, allow
p, role:alpha-connection-manager, repositories, update, alpha-cred-lab/https://git.example.com/alpha/credential-scope-lab.git, allow
p, role:alpha-connection-manager, clusters, get, alpha-cred-lab/https://alpha-kube.example.com:6443, allow
p, role:alpha-connection-manager, clusters, create, alpha-cred-lab/https://alpha-kube.example.com:6443, allow
p, role:alpha-connection-manager, clusters, update, alpha-cred-lab/https://alpha-kube.example.com:6443, allow
```

Group-to-role mappings are managed separately. This example omits `delete`; connection deletion needs should be evaluated around management lifecycle. A scoped cluster's object is `<project>/<server-url>`; unscoped clusters use server URL per current model. [Argo CD: RBAC clusters resource](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-clusters-resource).

These rules do not inspect all connection contents. Someone with update permissions can affect credentials/namespace lists through editable fields; an exact URL does not restrict the token contents or namespaces they supply. Ownership selection, review/validation, and actual external permissions are needed.

`argocd cluster add` can also provision permissions on the target cluster depending on options/version. This lesson does not use it as the default step just to attach a project; operators prepare connections with pre-reviewed permissions. [Argo CD CLI: cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/).

## 7. Secrets and control plane administration

The `project` field does not isolate Secret contents from anyone permitted to read Secrets via the Kubernetes API in the Argo CD namespace. Therefore:

- Restrict direct Kubernetes access to the control plane.
- Do not let tenants read/edit all Secrets just to register a repo themselves.
- Use RBAC-scoped self-service APIs or platform-controlled secret flows.
- Do not print full Secret YAML, `.data.config`, tokens, or private keys into support logs.
- Use non-secret templates/references in documentation and configuration sources where appropriate.

Project scope does not make a Git token read-only; that permission must be restricted at the Git provider. Kubernetes Roles/RoleBindings and effective principals determine cluster credential permissions. [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

If domains cannot share trust in control plane administrators or credential storage, a shared instance's project scope may be insufficient; evaluate architectural boundaries outside it.

## 8. Hands-on with two projects using prepared fixtures

The lab uses harmless private sources and two distinct lab cluster endpoints. The goal is testing source policy, credential selection, and cluster project membership separately. Do not create real tokens in this exercise, do not register production clusters, and do not try to read another team's secrets.

### 8.1. Input prerequisites

Operators prepare:

| Fixture | Project Alpha | Project Beta |
|---|---|---|
| Project | `alpha-cred-lab` | `beta-cred-lab` |
| Private repo with only lab ConfigMap | `https://git.example.com/alpha/credential-scope-lab.git` | `https://git.example.com/beta/credential-scope-lab.git` |
| Repository Secret | `alpha-lab-repository` | `beta-lab-repository` |
| Registered cluster | `alpha-target-lab` | `beta-target-lab` |
| Distinct server URLs | `https://alpha-kube.example.com:6443` | `https://beta-kube.example.com:6443` |
| Cluster Secret | `alpha-lab-cluster` | `beta-lab-cluster` |
| Pre-existing workload namespace | `alpha-cred-lab` | `beta-cred-lab` |

URLs are examples to replace with real authorized fixtures. Repository credentials read only the corresponding fixture. Cluster credentials are prepared with enough access for ConfigMaps in the lab namespace and necessary discovery/observation, without broad permissions just for the lesson.

For credential selection testing to be meaningful, no unscoped connection or credential template should allow Beta to read Alpha's private repo. If another valid path exists, record it and redesign the fixture rather than deleting shared credentials to force a result.

Server/CRDs support the fields used. Applications in this lesson are all manual sync, with no auto-recreating ApplicationSet/parent, no remote bases/dependencies, and no sensitive content. Read access to non-secret connection info and management of the exact lab projects/Applications are needed.

### 8.2. Project manifests

Alpha:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: alpha-cred-lab
  namespace: argocd
spec:
  sourceRepos: []
  destinations: []
  permitOnlyProjectScopedClusters: true
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  clusterResourceWhitelist: []
```

Beta has the same structure, changing `metadata.name` to `beta-cred-lab`. Sources/destinations are added via prepared scoped registrations, allowing observation that effective policy is not just the declared YAML lists.

Projects are created via the lab management source; then operators create registrations from templates and real data. Alpha's cluster Secret has `project: alpha-cred-lab`, `namespaces: alpha-cred-lab`; Beta uses the matching pair. Do not apply templates containing credential placeholders.

### 8.3. Reading non-secret information

Commands use Bash:

```bash
CONTROL_CONTEXT=training-control
ARGO_CONTEXT=training-argocd
ARGO_NAMESPACE=argocd
ALPHA_TARGET_CONTEXT=training-alpha-target
BETA_TARGET_CONTEXT=training-beta-target

argocd version --argocd-context "$ARGO_CONTEXT"
argocd repo list --argocd-context "$ARGO_CONTEXT"
argocd cluster list --argocd-context "$ARGO_CONTEXT"
```

Visibility of entries via the API also depends on the current principal's RBAC. A tenant not seeing another project's connection may be the right outcome, not a registration error.

An appropriately privileged operator can read only these fields of the exact lab Secret:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get secret alpha-lab-repository \
  -o go-template='project={{index .data "project" | base64decode}}{{"\n"}}url={{index .data "url" | base64decode}}{{"\n"}}'

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get secret alpha-lab-cluster \
  -o go-template='project={{index .data "project" | base64decode}}{{"\n"}}server={{index .data "server" | base64decode}}{{"\n"}}namespaces={{index .data "namespaces" | base64decode}}{{"\n"}}clusterResources={{index .data "clusterResources" | base64decode}}{{"\n"}}'
```

Repeat with the exact Beta Secret names. Read only identifier/scope fields; do not print passwords, private keys, or `config`. Without Secret access, use information filtered by the operator; do not open namespace-wide read access just to do the lab.

Inspect live projects to compare declared fields and note which scoped registrations add implicit sources/destinations. Checking connections via API can use `repo get --project` with the specific URL; green connection status only proves that connection path works, not least privilege. [Argo CD CLI: repo get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_get/).

### 8.4. Lab repository contents

Each repo has a `manifests` path containing a ConfigMap; Alpha example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: credential-scope-demo
  labels:
    training.example.com/lab: project-credentials
data:
  owner: alpha-lab
```

Omit `namespace` so the Application uses its selected destination namespace. Beta has a similar config with `owner: beta-lab`. Distinct clusters/namespaces keep baseline ownership non-overlapping.

### 8.5. Baseline Applications

Alpha:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: alpha-credential-demo
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: alpha-cred-lab
  source:
    repoURL: https://git.example.com/alpha/credential-scope-lab.git
    targetRevision: main
    path: manifests
  destination:
    server: https://alpha-kube.example.com:6443
    namespace: alpha-cred-lab
  syncPolicy: {}
```

Beta uses its matching project/repo/server/namespace and name `beta-credential-demo`. Specify only `server` or `name` in Application destination per supported schema, rather than arbitrarily populating both.

Create Applications via the reviewed lab bootstrap. Refresh, inspect diff, and sync Alpha:

```bash
argocd app get alpha-credential-demo --refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app diff alpha-credential-demo \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app sync alpha-credential-demo \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$ALPHA_TARGET_CONTEXT" -n alpha-cred-lab \
  get configmap credential-scope-demo -o yaml
```

Repeat for Beta with corresponding details. Expect each project to render/sync its own ConfigMap. Record revision, project, connection, and destination. Do not enable prune/force/replace to work around connection errors.

`app diff` may use a non-zero exit code when differences exist; read output to distinguish it from render/authentication errors. If sources/destinations remain blocked, check project scope and version before adding wildcards.

### 8.6. Source negative case: Beta references Alpha's repo

Test fixture without automated sync and without resource-cleanup finalizers:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: beta-cross-repository-check
  namespace: argocd
spec:
  project: beta-cred-lab
  source:
    repoURL: https://git.example.com/alpha/credential-scope-lab.git
    targetRevision: main
    path: manifests
  destination:
    server: https://beta-kube.example.com:6443
    namespace: beta-cred-lab
  syncPolicy: {}
```

The lab manager creates the fixture via scoped Kubernetes API/bootstrap if needed to observe rejected specs. The Argo CD API may reject immediately upon create/validate; that is also evidence to record. **Do not sync the test fixture**.

Refresh/get to read the error. Since Beta has no explicit Alpha source and receives only Beta-scoped sources, expect source policy to block it. This case proves source restriction; it does not yet prove whether Alpha's credential could be used cross-project because execution has not reached accessing an authorized source.

### 8.7. Isolate the credential selection test case

Strictly within the lab project and harmless private repo, the lab manager temporarily adds Alpha's URL to Beta's explicit `sourceRepos`:

```yaml
spec:
  sourceRepos:
    - https://git.example.com/alpha/credential-scope-lab.git
```

Keep all other fields unchanged; Alpha's scoped registration remains owned by Alpha. Refresh the fixture with an appropriate hard refresh:

```bash
argocd app get beta-cross-repository-check --hard-refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

When the fixture is not public and no global fallback/template matches Beta, expect reading/rendering Alpha's repo to fail due to lacking valid credentials. Do not call sync even if output unexpectedly renders.

If rendering succeeds, find the actual access path: is the repo public, did a global connection/template match, did cache/status fail to refresh properly, or is another entry present in Beta? Successfully reading a URL does not by itself prove Alpha's scoped token leaked.

Restore Beta's `sourceRepos` to baseline. This is an intentional exception to separate two layers, not guidance for tenants to self-allow another team's sensitive repos.

### 8.8. Cluster negative case: explicit destination is insufficient when scoped is required

Create a separate Beta fixture using Beta's repo but pointing to Alpha's server/namespace. Keep it manual, without finalizers, and **do not sync**.

To isolate the permit-only condition, the lab manager can temporarily add Alpha's explicit destination to Beta:

```yaml
spec:
  destinations:
    - server: https://alpha-kube.example.com:6443
      namespace: alpha-cred-lab
  permitOnlyProjectScopedClusters: true
```

Do not create another cluster Secret for the same server under project Beta. Alpha's cluster remains owned by Alpha. When refreshing/validating the fixture, expect the destination to be blocked because the cluster does not belong to project Beta, even though the newly added explicit destination matches.

Record the denial layer and related project/endpoint. If the error is only connection/TLS or unreadable repo, that is insufficient to conclude the membership gate was tested. Restore Beta's destinations to baseline; there is no need to disable permit-only or cross-sync to prove impact.

### 8.9. Namespace scope requires no cross-write test

Alpha's baseline cluster Secret has `namespaces: alpha-cred-lab`. Compare implicit destinations against design. Evaluate which layer blocks an Alpha Application targeting another namespace; if practicing, use only non-syncing validation fixtures in an isolated environment.

Do not remove `namespaces` from an active connection just to see how it expands. That change can affect multiple Applications. This lesson already noted the consequence: a connection without namespace restrictions can add wildcard destinations to effective project policy.

### 8.10. Clean up in an order preserving manageability

1. Restore Beta's temporary `sourceRepos`/`destinations`.
2. Delete negative-case fixtures confirmed to have created no workloads, choosing non-cascade for that purpose.
3. If cleaning up baseline, verify Applications manage only lab ConfigMaps, then clean up via appropriate lifecycle mechanisms.
4. Verify ConfigMaps are gone or handed over before removing cluster connections.
5. Remove lab registrations only when no Applications still require them.
6. Revoke credentials at the issuer if they served only this exercise.

Deleting a connection Secret is not equivalent to revoking tokens on Git/clusters and does not guarantee workloads are deleted. Removing cluster credentials too early can leave cleanup without the required access path.

Report four outcomes separately: source policy denial, missing valid credential, cluster membership denial, and actual Kubernetes permissions. Do not lump them all under a single “project isolation works” label.

## 9. Credential rotation and revocation

Every credential needs an owner, scope, issuer, and rotation workflow.

| Action | Additional checks |
|---|---|
| Change repository project | Applications using it, remaining global/template fallbacks |
| Change cluster project | Affected implicit destinations and permit-only gates |
| Narrow/expand namespaces | Watch/reconciliation scope, existing resources to keep/clean up |
| Replace Git token | New token permissions, connection status, and refresh on right project |
| Replace cluster credentials | New principal, TLS, and API verbs needed for operations |
| Delete Argo CD registration | Are credentials still active at issuer, and who manages workloads next? |

Green connection status is not enough: overly broad tokens also connect successfully. Include negative cases for out-of-scope projects/repos/namespaces/actions that the design must reject.

If Secrets are synced by an operator/secret manager, edit the proper management source; manual patches may be overwritten. Keep scope changes reviewed and audited because they can alter effective project source/destination permissions.

## 10. ApplicationSet and multiple sources

Multi-source Applications require appropriate policies and credentials across the entire source set, not just the first source. Chart dependencies/remote bases are also part of the trust and source-access model to review.

ApplicationSet Git generators have limitations when the `project` field is templated from data. Current documentation notes cases where templated projects require unscoped repositories for the corresponding generator. Check design/templates for your exact version before converting global connections to scoped ones. [Argo CD: Project-scoped repository restrictions](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

Do not drop scopes just to “make it run” without checking who edits generator sources and whether broader projects can be chosen. Keep template boundaries clear, inspecting outputs and source managers' permissions.

## 11. Layer-by-layer diagnostics

| Symptom | Priority checks |
|---|---|
| URL disallowed by project | Effective `sourceRepos`, added scoped repos, deny rules, exact project name |
| URL allowed, Git asks for authentication | Project connection, global fallback/template, token and Git-side permissions |
| Tenant does not see entries in list/UI | RBAC `get` on `repositories`/`clusters` and scoped objects |
| Cluster registered, destination blocked | Cluster's project, permit-only, namespaces, effective policy |
| `destinations` empty yet deploys succeed | Is a scoped cluster adding implicit destinations? |
| More namespaces accepted than expected | Secret missing `namespaces`, other policies, or broad credentials |
| Kubernetes Forbidden during sync | Principal, Role/RoleBinding, verb/resource/namespace in target cluster |
| Duplicate URLs/servers cause confusing results | Entries, scopes, fallbacks, and lookup behavior for exact version |
| Credentials revert to old data after rotation | Which operator/GitOps/secret manager is writing from source? |

Secret-free checklist:

```text
Argo CD server/CRD version:
Application namespace/name/project:
Repository URL and project connection:
Related unscoped connection/template:
Cluster name/server and project connection:
Namespaces/clusterResources:
permitOnlyProjectScopedClusters:
Effective policy sources and implicit additions:
Principal/permission types on Git or Kubernetes:
Allowed and denied test cases:
Owner and rotation/revocation process:
```

## 12. Check your understanding

**1. Is placing a repository Secret in Alpha's namespace equivalent to `project: alpha`?**

No. Project scope is a supported field in the registration, not inferred from arbitrary namespaces.

**2. Beta can read Alpha's public repo when policy allows the URL—is that enough to conclude Alpha's token was used cross-project?**

No. You must verify the actual access path and credentials; public access/global fallback can explain the result.

**3. If `destinations` is empty in YAML, is deployment guaranteed to be blocked everywhere?**

No, if a project-scoped cluster adds implicit destinations under effective configuration.

**4. To ensure Beta only uses Beta's cluster, is binding Alpha's cluster to project Alpha enough?**

Do not assume so. Beta's policy, permit-only where appropriate, related permission layers, and cross-verification cases are needed.

**5. Do `namespaces` and `clusterResources` narrow bearer token permissions in Kubernetes?**

No. They are Argo CD processing settings; credential permissions must be restricted in cluster authorization.

**6. Does deleting a repository connection automatically revoke the token at the Git provider?**

No. Revocation at the issuer is a separate part of the credential lifecycle.

Project scope is valuable when paired with connection-management RBAC, effective source/destination policies, and least-privilege credentials in external systems. Checking implicit permissions and fallback paths helps avoid a configuration that looks narrow in YAML yet acts broader at runtime.