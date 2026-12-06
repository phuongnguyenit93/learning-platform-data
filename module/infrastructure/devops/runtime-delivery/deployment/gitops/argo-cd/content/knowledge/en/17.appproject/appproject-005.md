# Managing Project-Scoped Repositories and Clusters

## Objectives and Context

When multiple teams share Argo CD, administrators may want each team to self-manage repository or cluster connections within its own AppProject scope. Project-scoped registration provides this capability via the `project` field on registered repositories and clusters.

This lesson belongs to the AppProject chapter of DEVOPS_ARGO_CD. It helps you distinguish three layers: who can manage connection entries in Argo CD, which sources/destinations Applications can use, and what permissions the actual credentials hold in Git or Kubernetes. You will also inspect implicit permissions arising from scoped registrations, rather than only reading `sourceRepos` and `destinations` lists in YAML.

Illustrative scenario:

~~~text
Shared Argo CD
├── AppProject team-a
│   ├── Repository A scoped to project team-a
│   └── Cluster entry A scoped to project team-a
└── AppProject team-b
    ├── Repository B scoped to project team-b
    └── Separate destination usage rules
~~~

`team-a` is the AppProject name, not the Argo CD installation namespace, Kubernetes context, or Git organization. Attaching a connection to a project does not create a new Git server or physical cluster.

## 1. Registration, policy, and backend permissions are three layers

| Layer | Examples | Question answered |
| --- | --- | --- |
| Connection entry in Argo CD | Repository Secret, cluster Secret, `project` field | Which connections belong to the project's management scope? |
| Application usage policy | Effective project, source/destination/resource rules | What can Applications in the project pull from and deploy to? |
| Permissions at target system | Git token, SSH key, Kubernetes ServiceAccount/IAM | When calling APIs, what can the credentials actually read/write? |

For example, someone allowed to update a `team-a` cluster entry can change the endpoint or credentials within their granted RBAC scope. That permission differs from syncing Applications and from administering the Kubernetes cluster.

Similarly, a Git read credential can read only the repositories the Git provider permits. Setting `project: team-a` does not make a Git token stronger or reduce its permissions at the provider.

### 1.1. Entries without a project are unscoped

For example, a repository registration without `project` is a shared entry under Argo CD's model. Applications/projects must still satisfy relevant policies to use it; "unscoped" does not mean every Application can always deploy from that source.

Entries with `project` set are managed within the corresponding project scope. This feature supports self-service when RBAC is properly configured. [Argo CD Project-scoped Repositories and Clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

### 1.2. Permission to view an entry does not mean permission to deploy

Someone may be allowed to view repository/cluster entries for diagnostics without having permission to create or sync Applications. Conversely, a sync account may lack permission to update credentials.

When testing, use the team's actual identity. Results from an admin account do not prove that project users are properly restricted.

## 2. Declaring a project-scoped repository

### 2.1. Via CLI

Example registering a Git repository:

~~~powershell
argocd repo add https://git.example.com/team-a/deployments.git --type git --project team-a --argocd-context shared-cd
~~~

For private repositories, add an appropriate authentication mechanism following your environment's credential workflow. The `--project` flag sets the registration's project; `--name` is only an entry name when required or allowed by the repository type, and does not replace URL and project.

Example Helm repository:

~~~powershell
argocd repo add https://charts.example.com/team-a --type helm --name team-a-charts --project team-a --argocd-context shared-cd
~~~

The CLI supports `--project` for repositories; configuring Git/Helm/OCI and credentials also depends on the source type. [argocd repo add reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_add/).

Do not use `--upsert` to overwrite an entry serving another team just because it shares a URL or display name. Inspect the scope and owning source before updating.

### 2.2. Via declarative Secret

Sample Git repository registration structure:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: team-a-deployments-repository
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  name: team-a-deployments
  project: team-a
  url: https://git.example.com/team-a/deployments.git
  username: REPLACE_FROM_APPROVED_SECRET_SOURCE
  password: REPLACE_FROM_APPROVED_SECRET_SOURCE
~~~

Credential values are placeholders. Inject secrets through the secret mechanism used in your environment; do not commit plaintext tokens to Git just because the manifest has `kind: Secret`.

Structural points to verify:

- The Secret sits in the namespace Argo CD watches for configuration, typically `argocd`.
- The classification label is `argocd.argoproj.io/secret-type: repository`.
- The scope field is `stringData.project` when authoring the manifest; once stored, the value is base64-encoded under `data.project`.
- The Secret's `metadata.namespace` does not select the AppProject.
- The Secret's `metadata.name` is not the source URL used by Applications.

A repository may use an SSH key or another Git provider mechanism instead of username/password. Do not mix multiple authentication mechanisms without knowing which credential is being used.

### 2.3. Scoped registration adds the source to the effective project

An important point: a repository attached to a project is not merely a labeled credential. In the inspected code, when Argo CD retrieves the effective project, URLs of scoped repositories are merged into the `sourceRepos` set before evaluation.

Therefore:

~~~yaml
spec:
  sourceRepos: []
~~~

on an AppProject does not prove the project has no sources if repository registrations attached to that project still exist. This is how self-service works: someone authorized to register repositories can bring a source into the project's usable scope without directly editing the list in the AppProject.

The processing code also merges scoped clusters into destinations as covered in the next section. [GetAppProjectByName source code](https://github.com/argoproj/argo-cd/blob/master/util/argo/argo.go).

Governance implications:

- Permission to create/update repository registrations affects source boundaries.
- Removing a URL from AppProject YAML may not revoke the source if a scoped registration remains.
- Inventories must include AppProjects, scoped entries, and inherited configurations.
- Do not rely solely on the project's source list view as complete evidence.

If the organization wants only administrators to choose sources, do not grant broad self-service registration and expect `sourceRepos` in the local file to remain an independent barrier.

### 2.4. Credential scope is not a global ban on accessing the same URL

During repository lookup, the inspected code prioritizes entries with a matching project and has a fallback mechanism to unscoped entries in certain read paths. URL-based credential templates are also inputs to inventory. [Repository secret lookup source code](https://github.com/argoproj/argo-cd/blob/master/util/db/repository_secrets.go).

Therefore, "Repository A is scoped to team-a" must be understood accurately: that registration is project-scoped, not a global prohibition stopping `team-b` from ever reading the same URL via another path.

`team-b` can still access a public repository if its policy permits, or use its own/unscoped credentials if applicable. Evaluating credential isolation requires checking all registrations, templates, and permissions at the Git provider.

Do not arbitrarily add a `project` field to every `repo-creds` Secret and assume all credential templates have become project-scoped. Repository registrations and credential templates are two different configuration types.

## 3. Declaring a project-scoped cluster

### 3.1. Via CLI and permissions on the target cluster

Syntax example:

~~~powershell
argocd cluster add team-a-target-context --project team-a --name team-a-lab --namespace team-a-lab --service-account team-a-manager --system-namespace argocd-access --argocd-context shared-cd
~~~

The command uses two different contexts:

| Value | Meaning |
| --- | --- |
| `team-a-target-context` | Kubernetes context selecting the cluster to register |
| `--argocd-context shared-cd` | Argo CD API server receiving the registration |
| `--project team-a` | AppProject of the cluster entry |
| `--namespace team-a-lab` | Managed namespace declared for the entry |
| `--service-account` / `--system-namespace` | Prepared Kubernetes identity for managing resources |

Use this example only when the corresponding ServiceAccount/permissions are already established and verified. If `--service-account` is omitted, the CLI may create `argocd-manager` via its default flow; do not treat adding `--project` as automatically narrowing Kubernetes permissions. [argocd cluster add reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/).

Someone authorized to register a cluster in Argo CD still needs valid credentials for Argo CD to connect to that cluster. Argo CD permissions do not automatically grant permissions on the target Kubernetes cluster.

### 3.2. Via declarative Secret

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: team-a-target-cluster
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: cluster
type: Opaque
stringData:
  name: team-a-lab
  project: team-a
  server: https://api.team-a.example.com:6443
  namespaces: team-a-lab
  clusterResources: "false"
  config: |
    {
      "bearerToken": "REPLACE_FROM_APPROVED_SECRET_SOURCE",
      "tlsClientConfig": {
        "insecure": false,
        "caData": "REPLACE_WITH_BASE64_CA_DATA"
      }
    }
~~~

The template must be populated with valid credentials/trust before use. `config` is JSON inside a Secret string value; `namespaces` is a comma-separated string of namespaces when multiple namespaces are specified.

`server` must be an endpoint Argo CD can actually reach. A Kubernetes context is a local name in the registrant's kubeconfig, not a substitute for the server URL in Applications.

`namespaces`, `clusterResources`, and `project` each have distinct roles. The declarative setup documentation describes namespace restrictions and enabling cluster-scoped resources when namespaces are restricted. [Declarative Cluster Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

### 3.3. Implicit destinations: omitting namespaces can widen the scope

A project-scoped cluster adds destinations to the project during evaluation:

| Cluster registration | Implicit destination to expect |
| --- | --- |
| `project: team-a`, `namespaces` unrestricted | Cluster server with namespace `*` |
| `project: team-a`, `namespaces: team-a-lab` | Cluster server with namespace `team-a-lab` |
| No project attached | Not treated as a scoped cluster of `team-a` merely because of a similar name |

These implicit destinations are not necessarily written back to `AppProject.spec.destinations` or shown like explicitly declared entries in the UI. Thus an AppProject with `destinations: []` can still let its Applications deploy to a scoped cluster.

What needs checking is not just "is the project field filled in", but also "how wide does this entry make effective destination permissions".

### 3.4. permitOnlyProjectScopedClusters is an additional condition

Example:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-a
  namespace: argocd
spec:
  sourceRepos: []
  destinations: []
  permitOnlyProjectScopedClusters: true
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

`permitOnlyProjectScopedClusters: true` requires the destination cluster to belong to the project's scoped clusters, in addition to the destination matching policy. Without it enabled, a destination permitted by another configuration could point to a cluster outside the project.

The documentation describes this option as restricting Applications to sync only to clusters belonging to the same project. [Permit Only Project-scoped Clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

It does not mean:

- The project can only use a single namespace.
- Kubernetes credentials have had their permissions reduced.
- Cluster-scoped resources are automatically allowed.
- Two projects with identically named namespaces are isolated at the infrastructure layer.

If the registration does not restrict `namespaces`, enabling `permitOnlyProjectScopedClusters` can still allow the project to use multiple namespaces on that scoped cluster. Scope, namespaces, resource policies, and API permissions must all work together.

### 3.5. Do not assume each project gets an independent credential copy for the same cluster

Repositories and clusters have different lookup mechanisms. The inspected cluster code looks up clusters by server URL; this is not a guarantee that each project gets its own registration/credentials for the same endpoint.

Do not create multiple cluster Secrets with the same `server` for different projects and treat that as a supported isolation model that reliably selects credentials by `Application.spec.project`. Check the capabilities and constraints of your version/deployment. [Cluster lookup source code](https://github.com/argoproj/argo-cd/blob/master/util/db/cluster.go).

For shared clusters, design registration governance and explicit namespace/credential boundaries. Changing only the entry's `name` does not create a different physical cluster.

## 4. Granting RBAC to connection maintainers

### 4.1. RBAC objects differ from display names

| Entry type | RBAC object to understand |
| --- | --- |
| Scoped repository | `<project>/<repository-url>` |
| Scoped cluster | `<project>/<server-url>` |
| Unscoped cluster | Server URL, without project prefix |
| Application | Object set matching the environment's Application RBAC syntax |

For a cluster:

~~~text
Correct identifier form:
  team-a/https://api.team-a.example.com:6443

Display name does not replace server URL:
  team-a-lab
~~~

`clusters` RBAC controls managing/listing entries via API/UI/CLI. The object-building code uses the project and server URL, not the logical cluster name. [RBAC clusters resource](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-clusters-resource).

### 4.2. Example role to manage only needed connections

The following role section can be merged into AppProject `team-a` managed by an administrator:

~~~yaml
spec:
  roles:
    - name: connections
      groups:
        - team-a-connection-maintainers
      policies:
        - p, proj:team-a:connections, repositories, get, team-a/https://git.example.com/team-a/*, allow
        - p, proj:team-a:connections, repositories, create, team-a/https://git.example.com/team-a/*, allow
        - p, proj:team-a:connections, repositories, update, team-a/https://git.example.com/team-a/*, allow
        - p, proj:team-a:connections, clusters, get, team-a/https://api.team-a.example.com:6443, allow
        - p, proj:team-a:connections, clusters, create, team-a/https://api.team-a.example.com:6443, allow
        - p, proj:team-a:connections, clusters, update, team-a/https://api.team-a.example.com:6443, allow
~~~

This is an example of entry management permissions; it does not grant delete or Application sync permissions in the same snippet. Additional permissions should be decided separately by role.

Do not overwrite an existing project's entire `spec.roles` with this illustrative snippet. Merge it into the managed config source and verify real roles/groups.

Permission to create scoped repositories or clusters can widen effective usage policies. Therefore, this role should be treated as connection-administration privilege affecting the project's sources and targets, not merely permission to edit a harmless label.

### 4.3. Argo CD RBAC does not control every Kubernetes Secret edit path

If someone has direct Kubernetes permissions to create/patch Secrets in the Argo CD configuration namespace, they have a declarative path outside the Argo CD API. Testing CLI RBAC alone does not evaluate that permission.

Check permissions on:

- AppProject and Application CRs.
- Repository/cluster Secrets in the control plane namespace.
- Git/Helm/Kustomize sources managing the above configurations.
- SSO groups, default roles, and other broad policies.

An identity holding broad permissions from another role may still view or edit entries outside the project. Test the account's total effective permissions, not just the single policy line you added.

## 5. Credentials, trust, and inherited sources

### 5.1. Repo scope does not alter Git provider permissions

Attaching a repo to `team-a` does not revoke token permissions at the Git provider. If the token can read multiple repositories, provider scope remains just as broad. To narrow credentials, configure them at the provider and verify corresponding permissions.

If a repository is public, `team-b` can access its content via public access if `team-b`'s effective policy permits it. That is not evidence that `team-a`'s scoped credentials leaked across projects.

Credential templates and unscoped entries can also create alternative access paths. Declarative setup documentation describes URL-prefix templates and how matching prefixes are chosen, so templates must also be inventoried during evaluation. [Repository Credentials](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#repository-credentials).

### 5.2. Cluster scope does not alter Kubernetes RBAC

`namespaces` in the registration limits how Argo CD manages/observes according to configuration. It does not edit RoleBindings, ClusterRoleBindings, or IAM of the credentials on the target cluster.

Two separate pieces of evidence are therefore required:

~~~text
Applications are blocked by Argo CD policy outside scope
and
Credentials are genuinely not permitted to perform out-of-scope actions
~~~

Verify API permissions using the prepared deployment identity without printing tokens to logs. Discovery read, list/watch, and create/update/delete permissions per resource type may need separate checks.

Setting `clusterResources: "false"` alongside a namespaces restriction does not turn a `cluster-admin` token into a namespace-only token.

### 5.3. Effective policy comes from multiple sources

A complete inventory may consist of:

~~~text
Declared AppProject
+ global project / inheritance
+ project-scoped repository registrations
+ project-scoped cluster registrations
+ resource/namespace/permitOnly conditions
+ RBAC and actual credentials
~~~

This is not simple permission addition across all rules; some conditions can still deny. The goal of this list is to avoid missing configuration sources when explaining why an Application is or is not permitted to use a connection.

## 6. Notes for ApplicationSet

Project-scoped repositories are not automatically suitable for every Git generator. If an ApplicationSet fixes the corresponding project, using registrations in that scope can be designed according to version capabilities.

If a Git generator uses a templated project, the documentation states a limitation: that case only uses unscoped repositories for the generator. The project must be known early enough to choose the right connection; you cannot assume `project` is always inferred after reading a source that itself requires the project to be accessed.

Example requiring careful evaluation:

~~~yaml
spec:
  template:
    spec:
      project: '{{.project}}'
~~~

Do not switch a sensitive credential to unscoped just to make a generator error disappear without evaluating its usage scope.

With cluster generators, a cluster entry's project scope, the controller's permission to read Secrets, and fields templated into Applications are separate issues. Always verify the resulting Application has the right `spec.project` and destination; selecting an entry does not prove the generated Application is allowed to sync.

## 7. Lab: verifying scope and usage permissions

### 7.1. Lab scope

The lab assumes the following are ready:

- Argo CD context `shared-cd`, control plane namespace `argocd`.
- Control plane administrative Kubernetes context `management-lab`.
- A lab target cluster whose endpoint and credentials were prepared by an administrator.
- Target namespace `team-a-lab` exists.
- Repository A containing a test ConfigMap, under your control.
- An admin setup account and a team account to test RBAC separately.
- No auto-sync, hooks, or Force/Replace in lab Applications.

No new physical cluster needs to be created to follow this lesson. Registration must use an authorized lab endpoint and must not overwrite entries serving other environments.

Testing uses only a ConfigMap. Do not use namespaces holding real data.

### 7.2. Create project A with empty local lists

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: scoped-lab-a
  namespace: argocd
spec:
  sourceRepos: []
  destinations: []
  permitOnlyProjectScopedClusters: true
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

Create the management file and apply it to the control plane with the right context. If the environment has a global project applying to this project, record it and remove noise in the lab design or explicitly account for inherited policies.

### 7.3. Register scoped repository and cluster for A

The repository registration must contain:

~~~yaml
stringData:
  type: git
  project: scoped-lab-a
  url: https://git.example.com/lab/scoped-a.git
~~~

The cluster registration must contain:

~~~yaml
stringData:
  name: scoped-lab-target-a
  project: scoped-lab-a
  server: https://api.lab-a.example.com:6443
  namespaces: team-a-lab
  clusterResources: "false"
  config: REPLACE_WITH_VALID_JSON_AUTH_AND_TLS_CONFIG
~~~

The two snippets above show illustrative data fields, not complete Secrets. Use the full structures from sections 2/3 and populate valid credentials via your environment's management mechanism.

After registering, read back selected metadata of the entries. Do not print the full `Secret.data` in reports just to prove `project` is set.

### 7.4. Read inventory without printing credentials

Control-plane PowerShell example:

~~~powershell
$rawEntries = kubectl --context management-lab -n argocd get secrets -l 'argocd.argoproj.io/secret-type in (repository,cluster)' -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read connection entries' }

$entries = $rawEntries | ConvertFrom-Json

function Read-EntryText {
    param($Entry, [string]$Key)
    $encoded = $Entry.data.$Key
    if ([string]::IsNullOrEmpty($encoded)) { return '' }
    [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($encoded))
}

$entryInventory = @(
    foreach ($entry in $entries.items) {
        $entryType = $entry.metadata.labels.'argocd.argoproj.io/secret-type'
        [PSCustomObject]@{
            SecretName = $entry.metadata.name
            EntryType = $entryType
            Project = Read-EntryText $entry 'project'
            Name = Read-EntryText $entry 'name'
            URL = if ($entryType -eq 'repository') {
                Read-EntryText $entry 'url'
            } else {
                Read-EntryText $entry 'server'
            }
            Namespaces = Read-EntryText $entry 'namespaces'
            ClusterResources = Read-EntryText $entry 'clusterResources'
        }
    }
)
$entryInventory | Format-Table -AutoSize
~~~

Anyone running this command needs permission to read Secrets and must be authorized to administer configurations. The output selects only non-credential fields; raw data in the session must still be protected per environment procedures.

If you lack permission to read Secrets, use authorized API/UI views and ask an administrator to provide appropriate inventory metadata. Do not elevate a team account just for a convenient diagnostic command.

### 7.5. Prove project A uses its connections

Repository A has `manifests/config.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: scoped-a-marker
data:
  owner: scoped-lab-a
~~~

Omit `namespace` on the ConfigMap so the Application destination determines the namespace in the lab.

Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: scoped-a-demo
  namespace: argocd
spec:
  project: scoped-lab-a
  source:
    repoURL: https://git.example.com/lab/scoped-a.git
    targetRevision: REPLACE_WITH_FULL_COMMIT_SHA
    path: manifests
  destination:
    server: https://api.lab-a.example.com:6443
    namespace: team-a-lab
~~~

Replace URL, SHA, and server; apply the managed file, then:

~~~powershell
argocd app get scoped-a-demo --argocd-context shared-cd --refresh
if ($LASTEXITCODE -ne 0) { throw 'Failed to read Application A' }

argocd app sync scoped-a-demo --argocd-context shared-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Sync A failed; inspect condition by layer' }
~~~

Inspect the marker using the designated target Kubernetes context. Record:

- The project CR still has empty local `sourceRepos`/`destinations`.
- Both repository and cluster entries carry `project: scoped-lab-a`.
- The cluster entry specifies `team-a-lab`.
- The Application has the right project and syncs the ConfigMap into that namespace.

This is evidence that scoped entries participate in the effective policy. Do not conclude that empty lists in the CR equal locking down all sources/destinations.

### 7.6. Test a namespace outside the list

Create another lab Application using the same source and cluster, but destination namespace `team-other-lab`. Do not change the cluster registration to a wildcard to make the test pass.

After refresh, inspect the condition stating the destination is not permitted. Sync attempts must be blocked for the right policy reason, not merely because the namespace does not exist or credentials cannot connect.

Verify the marker does not appear in the out-of-scope namespace if that namespace was pre-created for the test. Do not use a real application's resource as a test object.

### 7.7. Test that project B cannot use A's cluster when permitOnly is enabled

To separate source and destination errors:

1. Create `scoped-lab-b` with `permitOnlyProjectScopedClusters: true`.
2. Prepare source B that project B is permitted to use and can access.
3. Set B's declared destination to server A and an appropriate lab namespace so the test does not fail solely for lacking a destination entry.
4. Do not register cluster A as a scoped cluster of B.
5. Create Application B using source B and destination A.
6. Refresh and inspect why the destination is rejected; sync attempts must not apply the ConfigMap.

Example project B snippet for testing:

~~~yaml
spec:
  sourceRepos:
    - https://git.example.com/lab/scoped-b.git
  destinations:
    - server: https://api.lab-a.example.com:6443
      namespace: team-a-lab
  permitOnlyProjectScopedClusters: true
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

The test point is that a declared destination exists, yet the cluster is not in B's scoped set. Do not use an unreachable source B and then treat a generic authentication error as proof `permitOnlyProjectScopedClusters` works.

### 7.8. Test entry management permissions with a team account

Using the team account, verify:

| Action | Expected result under the designed role |
| --- | --- |
| View entries in granted project | Succeeds |
| Create/update entry at granted URL/server | Succeeds in lab |
| Manage entries of another project | Denied |
| Create entry without a project using scoped permissions | Denied if no other permission grants it |
| Edit AppProject itself to open wildcards | Denied if the role is not granted it |
| Delete entry when role has only get/create/update | Denied |
| Sync Application when role only manages connections | Not automatically granted |

Do not use an admin account to conclude negative tests passed. If permissions come from a default role or another group, record those total permissions before interpreting results.

When running test commands, save `$LASTEXITCODE` immediately after the command and read the message to distinguish an RBAC denial from network, TLS, or credential errors.

## 8. Lifecycle of registrations and credentials

### 8.1. Rotation must preserve scope

When rotating tokens, SSH keys, certificates, or IAM mechanisms:

1. Identify the entry, project, URL/server, and dependent Applications.
2. Prepare new credentials with the right backend scope.
3. Update the right Secret/API/owning source.
4. Read back metadata to ensure `project`/`namespaces` fields were not lost.
5. Verify connectivity, rendering, and suitable lab/canary operations.
6. Revoke old credentials according to the provisioning system's workflow.

Do not create a temporary unscoped entry with the new credentials and forget to remove it, as it may create an unintended fallback.

Token expiration and re-issuance are real operational concerns. Do not copy a short-lived token into a cluster Secret and treat the registration as ready for long-term management.

### 8.2. Removing a registration does not revoke backend credentials

Deleting a repository entry from Argo CD does not delete the Git repository and does not revoke tokens at the Git provider.

Deleting a cluster entry does not delete the physical cluster or deployed workloads, nor does it prove the ServiceAccount/RoleBinding/credentials on the target cluster were removed. If a connection is removed too early, the controller may lose the ability to reconcile or clean up related Applications.

Before decommissioning:

- Inventory dependent Applications, ApplicationSets, and pipelines.
- Decide whether workloads are kept, handed over, or deleted.
- Complete cleanup requiring connectivity while credentials still work.
- Remove the registration in the right scope and owning source.
- Revoke backend credentials/permissions per separate responsibility.
- Reconcile remaining resources.

Do not delete a cluster Secret to deal with an Application stuck on a finalizer. Losing target information can alter the cleanup path and leave resources behind; it is not proof of successful deletion.

### 8.3. Changing project changes effective permissions

Changing the `project` field on a repository/cluster registration can affect the old project, the new project, and entry management permissions. This is not just changing a display label.

For scoped clusters, consider implicit destinations added/removed. For scoped repositories, consider URLs merged into the source set. In cluster API code, switching projects also checks update permissions on the relevant projects. [Cluster management API code](https://github.com/argoproj/argo-cd/blob/master/server/cluster/cluster.go).

Do not "temporarily switch to another project" to bypass an RBAC error without evaluating dependent Applications.

## 9. Evidence-based diagnostics

| Symptom | What to check |
| --- | --- |
| Entry does not appear for team user | Argo CD RBAC `get`, `project/URL/server` object, default role, and actual scope |
| Admin sees cluster yet Application is blocked | Effective project, destination, `permitOnly`, and resource rules |
| Project YAML is empty yet app still syncs | Scoped registrations, global project, and effective policy |
| Scoped cluster deploys to unintended namespace | Is `namespaces` missing/empty, other/inherited destinations, version |
| Scoped repository still readable from other project | Public source, unscoped entry/credentials, templates, separate credentials, and source policy |
| Repo registered yet auth fails | Token/key/provider, canonical URL, trust, and selected credential |
| Cluster connection test succeeds yet sync is Forbidden | Kubernetes RBAC/IAM by verb/resource/namespace |
| RBAC uses cluster name and fails to match | Switch object identifier to the right `project/server URL` |
| Git generator fails after scoping repository | Fixed vs templated project, generator limits, and credential scope |
| Credential patch reverted | Secret managed by GitOps or another secret controller |
| Two Secrets with same server behave confusingly | Duplicate endpoint registration model and version lookup; do not assume project auto-selects credentials |

When reporting errors, record entry name, project, URL/server, Application, and condition type. Do not include full tokens/passwords/config JSON.

A `Successful` connection status only indicates that the corresponding connectivity check passed. It does not prove all deployment permissions, namespace limits, and cleanup paths have been verified.

## 10. Self-check questions

**Does adding `project` to a repository Secret only change display grouping?**

No. The registration is project-scoped and can also add the source to effective policy. Registration management permissions must be designed accordingly.

**If an AppProject has empty `sourceRepos` and `destinations`, is nothing usable?**

Not if scoped registrations or other effective configurations exist. Policy sources must be inventoried.

**Does a cluster scoped to `team-a` without `namespaces` default to deploying only to namespace `team-a`?**

No. The implicit destination can be namespace `*`. The project name does not create a namespace restriction on its own.

**Does `permitOnlyProjectScopedClusters` replace Kubernetes RBAC?**

No. It adds a destination selection condition in Argo CD. Actual credential permissions at the API server must be restricted and verified separately.

**Should cluster RBAC use the name `team-a-lab` as the object?**

Not under the mechanism described here. The object uses the server URL, prefixed with the project if the entry is scoped.

**If another project can read a public repo, does that prove scoped credentials leaked?**

No. Check the policy and actual access paths, including public access, unscoped entries, and other credentials.

**Does deleting a cluster entry automatically delete workloads and revoke the ServiceAccount?**

No. Registrations, workloads, and backend credentials have separate lifecycles; a decommission plan covering all parts is needed.

## 11. Completion criteria

You have completed this lesson when you can:

- Correctly declare the `project` field on repository/cluster registrations.
- Distinguish control plane namespace, AppProject, contexts, and server URLs.
- Explain implicit sources/destinations added by scoped registrations.
- Evaluate `namespaces` alongside `permitOnlyProjectScopedClusters` and Kubernetes permissions.
- Design entry-management roles using the right `project/URL/server`, not display names.
- Prove via lab that an Application can use its own project's connections and is blocked on out-of-scope cases.
- Test permissions with a real team identity, not only an admin account.
- Rotate and remove registrations while preserving scope, ownership, and backend plans.
- Identify ApplicationSet limitations and related credential fallback paths.

Project-scoped repositories and clusters help delegate connection management to individual teams. To use that mechanism properly, track registered entries, effective policies, and backend permissions together; a `project` field or a single YAML list alone does not describe the entire GitOps delivery scope.