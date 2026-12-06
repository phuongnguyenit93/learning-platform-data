# Protecting Secrets Containing Repository, Registry, and Cluster Credentials

Secrets serving Argo CD can open paths into private repositories, registries, or other Kubernetes clusters. A Git read token can expose source code and manifests; a Git write credential can alter desired state; a cluster credential can allow operations on resources in target environments.

Therefore, protecting these Secrets must cover data at rest, API permissions, credential usage permissions, and revocation lifecycles. An interface hiding passwords or Secrets encoding data in base64 is not enough to conclude the system is protected.

This lesson classifies Secrets by consuming component, then builds ways to grant permissions, observe, and rotate credentials without putting secret values into diagnostic reports.

## 1. Identify which path each credential serves

A system may use the same registry or Git provider for multiple jobs while needing different credentials.

| Group | Consuming component | Permissions to evaluate |
|---|---|---|
| Git/Helm repository | Argo CD reading source | Read required repositories/charts |
| Repository credential template | Argo CD selecting credential by URL | Scope of sources covered by template |
| OCI chart/artifact source | Argo CD fetching source from registry | Read artifacts matching source type |
| Registry for Image Updater | Image Updater reading tags and metadata | Read image repositories being tracked |
| Registry for CI | Pipeline publishing images | Write artifacts within build scope |
| Registry for workload | Kubelet pulling images | Read images when starting containers |
| Git write-back | Image Updater or promotion bot | Write allowed branches/files or open PRs |
| Cluster connection | Argo CD accessing target API server | Effective verbs/resources/namespaces granted |

A single password "shared for everything" makes least privilege and revocation hard. If CI's token has push rights while the updater only needs read, sharing tokens makes an incident's blast radius larger than the job requires.

Do not place every Secret in the table above into the `argocd` namespace out of habit. Storage location must match the consumer. Runtime `imagePullSecrets` usually belong in workload namespaces; updater credentials belong where the controller can read them per the supported version mechanism.

## 2. Identifying Argo CD configuration Secrets

Argo CD uses labels to recognize certain configuration Secrets:

~~~text
argocd.argoproj.io/secret-type: repository
argocd.argoproj.io/secret-type: repo-creds
argocd.argoproj.io/secret-type: cluster
~~~

These values indicate the configuration type Argo CD processes, not a security level enforced automatically by Kubernetes.

A label named `team` or `environment` also does not automatically restrict data to being read only by that team or environment. Kubernetes RBAC and other controls decide who can call the API.

Do not invent `secret-type: registry` and expect every component to use the credential. How a registry is declared depends on whether it is an Argo CD Helm/OCI source, an Image Updater credential, or a Pod `imagePullSecret`.

### 2.1. Repository Secret

Illustrative structure:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: team-a-config-repository
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://git.example.com/team-a/config.git
  project: team-a
  username: "<repository-reader>"
  password: "<read-token-from-approved-source>"
~~~

This is a structure for reading comprehension, not a file with real credentials to commit directly to Git. Angle-bracket values must be provisioned through an appropriate secret management mechanism.

Other fields can hold SSH private keys, client certificates, or GitHub App credentials depending on connection type. See [Argo CD repository Secret examples](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-repositories-yaml/).

The `project` field expresses usage scope within Argo CD's mechanism. It does not turn the Kubernetes Secret into a resource readable only by members of that project via the Kubernetes API.

### 2.2. Credential template (`repo-creds`)

Templates allow reusing credentials for repositories with matching URLs:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: team-a-git-reader
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repo-creds
type: Opaque
stringData:
  type: git
  url: https://git.example.com/team-a/
  username: "<repository-reader>"
  password: "<read-token-from-approved-source>"
~~~

Using an overly broad prefix can cause the credential to be selected for more sources than intended. A prefix is a selection rule, not a substitute for Git provider policies or `AppProject`.

[Credential templates documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#credential-templates) describes matching the most specific prefix and the condition that a repository has no dedicated credential. Check actual URLs, trailing slashes/delimiters, overlapping templates, and per-repository credentials.

For instance, a repository with an old dedicated credential may not switch to a new template token after you rotate the template Secret. Rotation must verify the effective credential source.

### 2.3. Cluster Secret

A cluster connection can contain a bearer token, client key/certificate, or dynamic credential-fetching config via a suitable cloud/exec mechanism.

Illustrative structure:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-cluster-connection
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: cluster
type: Opaque
stringData:
  name: catalog-cluster
  server: https://api.cluster.example.com
  namespaces: catalog
  clusterResources: "false"
  config: |
    {
      "bearerToken": "<cluster-token>",
      "tlsClientConfig": {
        "insecure": false,
        "caData": "<base64-encoded-trusted-ca>"
      }
    }
~~~

Placeholders are not valid tokens or CAs to apply to a cluster. The example only helps identify fields that need protection and verification.

Per [cluster configuration in Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters), `namespaces` and `clusterResources` control the scope Argo CD manages. They do not automatically narrow the token's permissions on the target API server.

If the token has cluster-wide privileges, someone obtaining the token can call the API directly outside the scope Argo CD intended to use. Effective privilege boundaries must be enforced via RBAC or IAM on the target system.

## 3. "Registry Secret" is not a single format

### 3.1. Helm/OCI sources read by Argo CD

Argo CD can use repository Secrets for appropriate source charts or artifacts. Source type, URL, and fields like `enableOCI` must match the installed version and integration mechanism.

Do not arbitrarily switch between Helm OCI and native OCI URLs by adding/removing schemes without reading the source type's docs. The credential might be right while the Application uses the wrong connection mechanism.

Grant read access to needed charts/artifacts; do not default to a registry account with admin or full-project delete permissions.

### 3.2. Image Updater reading the registry

Image Updater has its own credential sources, such as references to Docker config Secrets or generic Secret fields. It does not automatically use all Argo CD repository Secrets the way you might guess.

[Image Updater authentication docs](https://argocd-image-updater.readthedocs.io/en/stable/basics/authentication/) describe sources such as Kubernetes Secrets, environment variables, and token-issuing scripts. Verify against your exact release and Secret read permissions.

A credential for the updater to read tags does not need a build pipeline's publish permissions. If the bot also needs Git write-back, the Git write credential is a separate permission path.

### 3.3. Kubelet pulling images

Kubernetes uses `imagePullSecrets` or an appropriate runtime credential mechanism to fetch images for Pods. That Secret must be declared where workloads use it.

Example reference in a Pod template:

~~~yaml
spec:
  template:
    spec:
      imagePullSecrets:
        - name: catalog-runtime-registry
~~~

This fragment does not grant Image Updater tag-read access and does not grant Argo CD chart-read access. It serves the workload image pull path.

Sharing the same Docker config format does not mean sharing the same identity. Separating by need lets you revoke one consumer without simultaneously cutting off every distribution path.

## 4. Access paths that need protection

```mermaid
flowchart LR
    A[Credential issuer] --> B[Kubernetes Secret in control plane]
    B --> C[Argo CD or Image Updater]
    C --> D[Git and registry]
    C --> E[Target cluster API]
    F[Users and automation with API rights] --> B
    G[Backups and audit] -.-> B
    H[Pods, exec, and admin privileges] -.-> C
```

Evaluate at least the following paths:

- Reading Secrets directly via the Kubernetes API.
- Retrieving data via `list`/`watch`.
- Running or modifying workloads capable of using Secrets.
- `exec`/debugging into containers holding credentials.
- Modifying Secrets or endpoint configs to affect connections.
- Reading backups, exports, or etcd data.
- Reading logs/artifacts containing diagnostic output.
- Taking over identities or permissions on target providers.

Do not focus solely on `get secret` while ignoring indirect usage paths. Protecting data and protecting the right to use credentials are two parts of the same problem.

## 5. Kubernetes RBAC, Argo CD RBAC, and AppProject have different scopes

| Layer | What does it control? | What can it not replace? |
|---|---|---|
| Control-plane Kubernetes RBAC | Who reads/modifies Secrets, Pods, Deployments in management cluster | Actual permissions in Git or target clusters |
| Argo CD RBAC | Who calls Argo CD API/UI actions | Direct Kubernetes API calls |
| AppProject | Allowed sources, destinations, and resource kinds per Argo CD | Token revocation at the provider |
| Target cluster RBAC/IAM | What the credential can do in the target cluster | Protecting stored token copies |
| Git/registry permissions | Which repositories a credential can read/write | Permissions to read the Kubernetes Secret holding the credential |

Someone restricted in the Argo CD UI can still read Secrets if they hold matching Kubernetes permissions. Conversely, being unable to read a token does not mean they cannot use Argo CD sync rights to apply permitted changes.

[Argo CD RBAC docs](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/) must be read alongside Kubernetes RBAC rather than treating one layer as covering everything.

### 5.1. List and watch are not just viewing names

Kubernetes `list` or `watch` on Secrets can return full data contents. A dashboard displaying only names does not turn server-side permissions into metadata-only.

[Kubernetes Secret good practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) emphasizes restricting these verbs as well as permissions to create Pods using Secrets.

Therefore, do not grant `list secrets` to everyone just to view inventory. You can provide a metadata report generated by a trusted component, with appropriate permissions and storage.

### 5.2. Workload create/modify permissions can lead to reading credentials

Someone able to create Pods in the control-plane namespace or modify a consumer's Deployment can create an unintended path to use Secrets, depending on admission controls and active permissions.

Permissions such as `pods/exec`, ephemeral containers, editing Pod templates, ServiceAccounts, RoleBindings, and impersonation must also be reviewed. Do not search Roles solely for `resources: ["secrets"]` to assess total access.

[Kubernetes RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) explains privilege escalation paths and least-privilege principles.

### 5.3. Do not let normal apps deploy into the Argo CD namespace

An Application capable of creating workloads in the control-plane namespace can reach identities and data more privileged than ordinary applications.

`AppProject` design must restrict destinations and resource kinds appropriately. Do not use one broad default project for every team and rely solely on Secret naming conventions.

With [project-scoped repositories and clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters), evaluate both registrations and permissions to create/modify them. Effective scope can include project-scoped config; do not read only an `AppProject` URL list and conclude all usage paths are revoked.

## 6. Example permission to read one Secret by name

An auxiliary consumer needing to read only one known Secret can use a narrow Role:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-registry-reader
  namespace: argocd
rules:
  - apiGroups:
      - ""
    resources:
      - secrets
    resourceNames:
      - catalog-registry-reader
    verbs:
      - get
~~~

This Role is an example for a specific consumer, not a replacement for the Roles of the application controller, API server, or all Argo CD components. Controllers needing `list`/`watch` to operate must be designed and verified separately.

A `RoleBinding` must bind the right `ServiceAccount`; creating a `Role` alone grants permissions to no one.

Points to understand:

- A `Role` applies within its declared namespace.
- `resourceNames` restricts names for matching requests.
- There is no built-in "read only Secrets with label `team-a`" RBAC rule.
- Kubernetes RBAC is additive; another broader Role can still grant access.
- `resourceNames` cannot restrict every type of resource-creation request.

[Kubernetes RBAC docs](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) note the limits of `resourceNames`, including that `list`/`watch` require matching field selectors if attempting that restriction.

### 6.1. Testing permissions with the actual identity

Example in an environment allowing impersonation:

~~~bash
CHECK_SA="catalog-registry-consumer"

kubectl auth can-i get secret/catalog-registry-reader \
  --namespace argocd \
  --as="system:serviceaccount:argocd:$CHECK_SA"

kubectl auth can-i list secrets \
  --namespace argocd \
  --as="system:serviceaccount:argocd:$CHECK_SA"

kubectl auth can-i get secret/catalog-cluster-connection \
  --namespace argocd \
  --as="system:serviceaccount:argocd:$CHECK_SA"
~~~

The expected result for the narrow example is allowing the first request and denying out-of-scope requests. If it fails, inspect all bindings for that identity rather than looking only at the Role you just wrote.

An error because the tester lacks impersonation rights differs from the tested identity lacking permission. Do not confuse the two cases in reports.

## 7. Limit permissions at Git and registry sources

Secrets in the cluster should hold only an identity with appropriate permissions.

### 7.1. Repository reader

Argo CD normally needs to read sources to render, not push to the same repository. Consider deploy keys, Git apps, or repository-scoped tokens per provider capabilities.

[Argo CD GitHub App credential docs](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#github-app-credential) describe the Contents read permission requirement for repository reads. Installation scope and repository lists must also be managed.

A GitHub App's private key remains a critical secret even though generated access tokens are short-lived. Do not call the whole system "free of long-lived secrets" if the root key is still stored.

### 7.2. Git write-back

Bots writing desired state must be separated from readers when permission needs differ. Restrict repositories, branches, and appropriate review mechanisms.

A token writing to a deployment branch can alter applications without directly reading cluster tokens. Evaluate it as a privilege affecting delivery, not merely "editing a text file."

Branch protection does not automatically stop a token from reading private data; both read and write rights must be reviewed.

### 7.3. Registry reader

Grant read access to tags/manifests of images being tracked. Do not use registry admin accounts or broad CI push credentials unnecessarily.

If a registry shares a token across multiple repositories, document the blast radius and how to rotate the token across all affected consumers. A Kubernetes label does not narrow a token's permissions at the registry.

## 8. Enforce cluster credential boundaries where actually enforced

A Cluster Secret may be the strongest credential in the control plane. Its permissions are decided at the target API server or cloud IAM.

A design should explicitly state:

~~~text
Identity:
Allowed namespaces:
API groups and resources:
Verbs:
Cluster-scoped permissions:
RBAC/ServiceAccount management permissions:
Secret read permissions:
Issuance and expiration method:
Revocation method:
~~~

Do not assume every workload deployment needs `cluster-admin`. At the same time, do not overlook indirect permissions: rights to create workloads, mount Secrets, or manage RBAC can have broader impact than a simple apply list.

If an application genuinely needs cluster-scoped resources, document that permission as a specific exception. A UI checkbox does not make that need less privileged.

### 8.1. Namespace registration is not a token sandbox

Configuring `namespaces: catalog` helps Argo CD scope operations by registration. If the token still holds broad rights in other namespaces, an extracted token can still exercise those rights via direct API calls.

Therefore, verify two directions:

- Is Argo CD configured with the right scope?
- Is the target identity actually denied when accessing out of scope?

### 8.2. Short-lived credentials need a consumer that knows how to renew

Copying a short-lived token into `bearerToken` does not give it a refresh mechanism just because its lifetime is shorter. Upon expiration, the controller can lose connectivity without a designed renewal path.

With cloud identities or exec credentials, verify Argo CD support, tools inside the image, root identity, trust policy, and target permissions.

Automatic token generation does not eliminate the need to protect ServiceAccounts, IAM roles, or trust-configuration rights. It shifts part of the problem from storing tokens to managing the token-issuing identity.

## 9. Protect Secrets at rest and in transit

### 9.1. Base64 and `stringData`

`data` holds base64 data; `stringData` accepts string input. Both represent sensitive values in the object when traversing the API.

Converting `stringData` to `data` is not security encryption. A Secret manifest containing base64 must still be handled as a real credential.

Do not place tokens in repository URLs, annotations, Secret names, or a ConfigMap just to avoid seeing a `password` field.

### 9.2. Encryption at rest

Verify the cluster has proper Secret encryption in storage and key management. On managed Kubernetes, confirm the service's actual protection scope; on self-managed clusters, inspect API server config.

[Kubernetes encryption at rest docs](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) explain configuring providers and handling existing data. Enabling a new config should not be assumed to have converted all old records or backups.

Encryption at rest does not block principals with API access from reading Secrets. It protects one storage layer; RBAC, identity, and auditing remain necessary.

### 9.3. TLS and trust

Keep TLS verification enabled for Git HTTPS, registries, and cluster APIs. For internal CAs or SSH known hosts, manage trust via supported mechanisms.

Do not bypass certificate/host verification as a permanent fix for connection errors. Credentials sent to an unverified endpoint can be exposed or misused.

Public CAs are usually not secret like private keys, yet the integrity of trust configuration is critical. Someone modifying trust or server URLs can influence which endpoints consumers trust.

## 10. Manage Secret sources and Secret modification rights

Read protection is not enough. Permission to modify a credential Secret can affect the entire delivery pipeline.

For example, someone modifying a cluster connection can change:

- API endpoint.
- Credential.
- CA or verification options.
- Registered project/namespace scope.

Someone modifying `repo-creds` can change URL prefixes and identities used across many sources. Thus, write access to Secrets must be treated as privileged connection-modification access.

### 10.1. Store desired configuration in a controlled location

You can use a secret management system to create cluster Secrets or store ciphertext via an organization-approved mechanism. Do not commit plaintext credentials to Git merely for declarative convenience.

Git can store metadata, policies, and appropriate references. If ciphertext exists, decryption permissions, history, and recoverability must be managed separately.

For bootstrap Secrets allowing Argo CD to read its own repository, there must be a recoverable starting point. Avoid circular dependencies requiring a credential inside the repository in order to fetch the first credential from that repository.

### 10.2. One clear source of ownership

If a Secret is managed by an operator or provisioning system, manual live edits can be overwritten. If Argo CD manages a Secret directly while an operator also updates the same data, contention can occur.

Document explicitly:

~~~text
Secret:
Canonical source:
Managing controller:
Who can create/edit:
Who can read/use:
Rotation procedure:
Recovery procedure:
~~~

Do not use `immutable: true` as a default for every credential. It may not fit rotations that update the same object. Review lifecycle and how consumers switch to new Secrets before choosing that mechanism.

## 11. Inspect configuration without printing secret values

Authorized administrators may need an inventory, yet reports usually require only metadata.

Example:

~~~bash
kubectl -n argocd get secrets \
  -l 'argocd.argoproj.io/secret-type in (repository,repo-creds,cluster)' \
  -o custom-columns='NAME:.metadata.name,TYPE:.metadata.labels.argocd\.argoproj\.io/secret-type,CREATED:.metadata.creationTimestamp'
~~~

The command does not print `data` in the selected output. However, the account performing `list` still has API permission to receive Secret contents; this is not a way to grant metadata-only permissions.

Updater or workload registry Secrets may lack those labels and thus will not appear. Inventory must be based on consumers and management sources, not just a label selector.

### 11.1. Check key names without exposing values

Example for a repository Secret you are permitted to read:

~~~bash
kubectl -n argocd get secret team-a-config-repository \
  -o go-template='{{range $key, $value := .data}}{{$key}}{{"\n"}}{{end}}'
~~~

The command prints only key names. Key names can still be internal information, yet are often sufficient to spot missing `url`, `username`, or required fields without printing tokens.

Do not base64-decode an entire Secret just to ask "does it have the right structure?" Access values only when there is a specific diagnostic reason and use an appropriate procedure.

### 11.2. Status reports instead of credentials

A connection report should contain:

~~~text
Secret reference:
consumer:
provider/endpoint:
credential source version or change ID:
fresh check timestamp:
operation attempted:
result:
errors stripped of sensitive values:
~~~

Do not paste tokens, private keys, or Docker auth strings into tickets, chat, screenshots, or PR comments.

Argo CD has sensitive-data masking on its API/log paths, yet do not assume every external plugin, wrapper, proxy, and script masks similarly. Custom diagnostic output itself must also be checked.

## 12. Rotation includes switching consumers and revoking old credentials

A general workflow:

~~~mermaid
flowchart LR
    A[Inventory consumers] --> B[Issue new credential]
    B --> C[Verify narrow permissions]
    C --> D[Update Secret source]
    D --> E[Consumer reads new value]
    E --> F[Prove new access succeeds]
    F --> G[Revoke old credential]
    G --> H[Monitor post-rotation]
~~~

A Secret having a new `resourceVersion` proves only that the object changed. It does not prove every consumer is using the new credential.

### 12.1. Repositories and credential templates

Check whether the repository has a dedicated credential or uses a template. After rotating the token, perform a fresh source check or render an uncached revision in a supported way, and cross-check provider audits if available.

A cached clone that succeeded earlier is not proof the new token still has sufficient permissions.

With SSH keys or GitHub App keys, verify both the stored key and corresponding permissions at the provider. Deleting a key from a Secret does not automatically remove public keys or installation permissions at the source.

### 12.2. Registry credentials

Check consumer credential caches. Registry configs, per-image references, and environment variables have different update behaviors.

[Image Updater registry docs](https://argocd-image-updater.readthedocs.io/en/stable/configuration/registries/#credentials-caching) describe credential caching and expiry. Updating a Secret may need a TTL-driven re-read or a suitable rollout depending on source.

Updater success does not prove `kubelet` has switched runtime credentials. If the two paths use different Secrets, two separate cutover procedures may be needed.

### 12.3. Cluster credentials

Identify the authentication type upfront: bearer token, client certificate, or cloud identity. Do not use one generic rotation command for all of them.

Test target API access with the new identity within its allowed scope and confirm the controller actually uses the new config. Cached connection status might not reflect the latest authentication attempt.

Do not revoke a ServiceAccount or IAM role shared across many consumers just to replace one registration's credential without reading the inventory first.

### 12.4. Revocation at the issuing authority

Deleting a repository Secret from Argo CD does not automatically invalidate the Git token. Deleting a cluster registration does not prove the bearer token was revoked on the target cluster.

Revocation must be executed at the provider or target permission system per that credential's mechanism. Afterward, update or remove unneeded copies.

If the procedure fails partway through, record the exact state: which credential the Secret points to, whether the old credential remains valid, and which consumers switched. Do not report rotation complete simply because a new token was created.

## 13. Auditing must record who did what, without copying secrets

Three audit sources can complement each other:

| Source | Evidence |
|---|---|
| Kubernetes control plane | Identities reading/modifying Secrets, editing workloads or RBAC |
| Argo CD | Callers of repository/cluster/application operations |
| Git, registry, target cluster, or cloud IAM | Credentials used and operations executed at source/target |

Kubernetes audit policies should be designed not to write request/response bodies containing Secrets into common log stores.

Illustrative fragment:

~~~yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    namespaces:
      - argocd
    resources:
      - group: ""
        resources:
          - secrets
~~~

This is a directional fragment inside a full audit policy. Rule order matters: a broader rule listed earlier can take precedence. Do not replace an entire cluster audit policy with an example covering only one resource group.

[Kubernetes Auditing docs](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) describe audit levels and rule matching order. `Metadata` logs requests without Secret bodies on that path.

Also check proxies, admission webhooks, backup jobs, and debug tools. Data can be logged at another layer even when the Secret audit rule is right.

### 13.1. Signals worth monitoring

- Bulk Secret reads outside normal operational cadence.
- Human identities beginning to `list`/`watch` Secrets regularly.
- Changes to URLs, CAs, or credential templates outside approved changes.
- Unusual creation of RoleBindings, Pods, or `exec` sessions in the control-plane namespace.
- Repository/cluster tokens used from unexpected sources.
- Repeated authentication failures following a credential change.

These are suggestions for building environment-specific observability, not a list guaranteed to catch all incidents. Baseline legitimate controller activity to avoid alerts from normal operations.

## 14. Backups, exports, and recovery

Backups can contain all credentials even if called "Argo CD configuration backups."

Elements to manage:

- Permissions to create and download backups.
- Encryption and where backup keys are held.
- Retention and copies outside the primary store.
- Backup job logs.
- Temporary exports on workstations or CI.
- Ability to re-issue credentials from issuing systems after an incident.

[Argo CD disaster recovery docs](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/) provide export/import mechanisms. Output can contain sensitive config data that must be treated as a privileged copy, never stored in ordinary repositories or tickets.

Do not place backup decryption keys where the same privilege group can download both if separation of access is required.

### 14.1. Restoring can bring back old credentials

After restoring from a backup taken before a rotation, Secrets may contain revoked tokens.

Restore runbooks must reconcile against source credential versions and re-issue per procedure rather than trying to re-enable old tokens to match the backup.

If old credentials were not revoked, a restore can also create an extra consumer using an old identity outside inventory. Therefore, verifying a fresh connection post-restore is part of recovery, not just seeing Pods Running.

## 15. Handling exposed credentials

Once a token or private key is confirmed to have appeared outside its permitted boundary, deleting lines in Git or logs is insufficient.

A response framework:

1. Identify which credential it is and its permissions at source/target.
2. Contain consumers and running operations per incident procedure.
3. Revoke or disable the exposed credential at the issuing system.
4. Issue a new credential with appropriate permissions and cut over consumers.
5. Search for remaining copies in Git history, artifacts, backups, and logs.
6. Inspect audits to assess unintended usage.
7. Verify valid access works and out-of-scope access is denied.
8. Document root cause and changes to prevent recurrence.

Do not continue using an exposed token simply because the repository was subsequently made private. A copy may already have left the system.

If a highly privileged cluster credential is exposed, investigation scope is not limited to Secrets inside Argo CD. Assess impact on the target cluster, including whether additional permissions or credentials were created using the token's rights.

Cleaning history and revocation are two separate actions. Rewriting Git history can reduce ongoing exposure, yet it does not invalidate a credential already copied.

## 16. Practice with synthetic credentials and narrow permissions

Use a dedicated lab namespace and identity. Do not use production tokens to test read capability.

### 16.1. Build a value-free inventory

Create a design table:

| Lab Secret | Consumer | Source/target | Needed permissions | Revocation method |
|---|---|---|---|---|
| `lab-repo-reader` | Lab Argo CD | Lab Git repo | Read | Remove permissions in Git |
| `lab-registry-reader` | Lab Updater | Lab image repo | Read | Revoke robot/token |
| `lab-cluster-connection` | Lab Argo CD | Target lab namespace | Specific verbs | Revoke at target |

Record only references and needed metadata. Do not fill tokens into the table.

### 16.2. Testing Kubernetes boundaries

For a lab ServiceAccount allowed to read only `lab-registry-reader`:

- `get` request for the permitted Secret must succeed.
- `get` requests for other Secrets must be denied.
- Unneeded `list secrets` must be denied.
- Permissions to create Pods or `exec` must be evaluated separately.

Execute using `auth can-i` commands or tests permitted by the environment. Results apply only to the exact identity and bindings being tested.

### 16.3. Testing provider boundaries

The lab Git reader reads the allowed repo yet cannot read an out-of-scope test repo. The registry reader reads needed images yet lacks publish rights. The cluster identity accesses the target namespace and is denied outside its set scope.

Do not use a token name like `read-only` alone as evidence. Actual provider policies decide permissions.

### 16.4. Testing rotation and restore

1. Issue a new lab credential.
2. Update the Secret source.
3. Refresh the consumer via its supported mechanism.
4. Prove a new access succeeds.
5. Revoke the old credential.
6. Prove the old path is no longer valid per provider semantics.
7. Test restoring old lab config in an isolated environment and confirm the runbook identifies stale credentials.

The exercise does not need to print credential values. Use change IDs, timestamps, and audits to link evidence.

## 17. Reporting results with explicit boundaries

Sample record template:

~~~text
Credential class:
Secret namespace/name:
Consumer:
Canonical source:
Provider target:
Effective permissions:
Kubernetes access checked:
Indirect workload/exec access checked:
Encryption-at-rest evidence:
Rotation method:
Fresh connection evidence:
Old credential revocation evidence:
Backup/restore handling:
Unverified limitations:
~~~

Distinguish conclusions clearly:

~~~text
Secret exists
  ≠ consumer is using it

UI does not display token
  ≠ Kubernetes API cannot read token

Connection previously succeeded
  ≠ new credential has been verified

Deleting registration
  ≠ revoking permissions at provider
~~~

Protecting connection Secrets well means knowing which doors a credential opens, who can read or use it, and how to close those doors when needed. From repository readers to cluster credentials, every path needs an owner, right-sized permissions, a clear provisioning source, and evidence for both cutover and revocation.